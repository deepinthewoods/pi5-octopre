/*
 * Low-cost 16-control ADC for the four-layer HAT.
 *
 * Copyright (c) 2026 pi-hat contributors
 * SPDX-License-Identifier: MIT
 *
 * One CH32V003F4P6 samples two banks of eight controls through two 74HC4051
 * analog multiplexers.  Its hardware I2C slave answers at both 0x48 and 0x49,
 * preserving the two-ADS7830 interface expected by the Raspberry Pi software.
 */

#include "ch32fun.h"
#include <stdint.h>

#ifndef I2C_STAR2_DUALF
#define I2C_STAR2_DUALF ((uint16_t)0x0080)
#endif
#ifndef I2C_OADDR2_ENDUAL
#define I2C_OADDR2_ENDUAL ((uint16_t)0x0001)
#endif

static volatile uint8_t active_bank;
static volatile uint8_t last_command[2] = {0x84, 0x84};
static volatile uint8_t samples[2][8];

/* ADS7830 Table 2 single-ended selection is 0,2,4,6,1,3,5,7. */
static inline uint8_t command_to_channel(uint8_t command)
{
    uint8_t selection = (command >> 4) & 7;
    return ((selection << 1) & 6) | (selection >> 2);
}

static inline void mux_select(uint8_t channel)
{
    funDigitalWrite(PD4, channel & 1);
    funDigitalWrite(PD5, (channel >> 1) & 1);
    funDigitalWrite(PD6, (channel >> 2) & 1);
}

static void adc_init(void)
{
    RCC->CFGR0 = (RCC->CFGR0 & ~RCC_ADCPRE) | RCC_ADCPRE_DIV8;
    RCC->APB2PCENR |= RCC_APB2Periph_GPIOA | RCC_APB2Periph_GPIOC |
                      RCC_APB2Periph_GPIOD | RCC_APB2Periph_ADC1;

    /* The two 4051 common pins feed ADC channels 0 and 1. */
    funPinMode(PA2, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PA1, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD4, GPIO_CFGLR_OUT_10Mhz_PP);
    funPinMode(PD5, GPIO_CFGLR_OUT_10Mhz_PP);
    funPinMode(PD6, GPIO_CFGLR_OUT_10Mhz_PP);
    mux_select(0);

    RCC->APB2PRSTR |= RCC_APB2Periph_ADC1;
    RCC->APB2PRSTR &= ~RCC_APB2Periph_ADC1;
    ADC1->RSQR1 = 0;
    ADC1->RSQR2 = 0;
    ADC1->RSQR3 = 0;
    /* Long acquisition time tolerates the 4051 on-resistance comfortably. */
    ADC1->SAMPTR2 = 0x00ffffff;
    ADC1->CTLR2 = ADC_ADON | ADC_EXTSEL;
    ADC1->CTLR2 |= ADC_RSTCAL;
    while (ADC1->CTLR2 & ADC_RSTCAL) {}
    ADC1->CTLR2 |= ADC_CAL;
    while (ADC1->CTLR2 & ADC_CAL) {}
}

static uint16_t adc_read(uint8_t channel)
{
    ADC1->RSQR3 = channel & 7;
    ADC1->CTLR2 |= ADC_SWSTART;
    while (!(ADC1->STATR & ADC_EOC)) {}
    return ADC1->RDATAR & 0x03ff;
}

static void sample_controls(void)
{
    for (uint8_t channel = 0; channel < 8; ++channel) {
        mux_select(channel);
        /* Both source nodes are already filtered; this delay only settles the
           two common buses and the ADC sample-and-hold after switching. */
        Delay_Us(10);
        (void)adc_read(0);
        samples[0][channel] = (uint8_t)(adc_read(0) >> 2);
        (void)adc_read(1);
        samples[1][channel] = (uint8_t)(adc_read(1) >> 2);
    }
}

static inline uint8_t current_result(void)
{
    uint8_t bank = active_bank;
    uint8_t command = last_command[bank];
    if (!(command & 0x80)) {
        return 0;
    }
    return samples[bank][command_to_channel(command)];
}

static void i2c_init(void)
{
    funPinMode(PC1, GPIO_CFGLR_OUT_10Mhz_AF_OD);
    funPinMode(PC2, GPIO_CFGLR_OUT_10Mhz_AF_OD);
    RCC->APB1PCENR |= RCC_APB1Periph_I2C1;
    RCC->APB1PRSTR |= RCC_APB1Periph_I2C1;
    RCC->APB1PRSTR &= ~RCC_APB1Periph_I2C1;

    I2C1->CTLR1 = I2C_CTLR1_SWRST;
    I2C1->CTLR1 = 0;
    I2C1->CTLR2 = (FUNCONF_SYSTEM_CORE_CLOCK / 1000000) & I2C_CTLR2_FREQ;
    I2C1->CTLR2 |= I2C_CTLR2_ITBUFEN | I2C_CTLR2_ITEVTEN |
                   I2C_CTLR2_ITERREN;
    I2C1->OADDR1 = (uint16_t)0x48 << 1;
    I2C1->OADDR2 = ((uint16_t)0x49 << 1) | I2C_OADDR2_ENDUAL;
    I2C1->CTLR1 = I2C_CTLR1_PE | I2C_CTLR1_ACK;

    NVIC_EnableIRQ(I2C1_EV_IRQn);
    NVIC_SetPriority(I2C1_EV_IRQn, 2 << 4);
    NVIC_EnableIRQ(I2C1_ER_IRQn);
    NVIC_SetPriority(I2C1_ER_IRQn, 2 << 4);
}

void I2C1_EV_IRQHandler(void) __attribute__((interrupt));
void I2C1_EV_IRQHandler(void)
{
    uint16_t status1 = I2C1->STAR1;

    if (status1 & I2C_STAR1_ADDR) {
        uint16_t status2 = I2C1->STAR2; /* also clears ADDR */
        active_bank = (status2 & I2C_STAR2_DUALF) ? 1 : 0;
        if (status2 & I2C_STAR2_TRA) {
            I2C1->DATAR = current_result();
        }
    }
    if (status1 & I2C_STAR1_RXNE) {
        last_command[active_bank] = (uint8_t)I2C1->DATAR;
    }
    if (status1 & I2C_STAR1_TXE) {
        I2C1->DATAR = current_result();
    }
    if (status1 & I2C_STAR1_STOPF) {
        (void)I2C1->STAR1;
        I2C1->CTLR1 |= I2C_CTLR1_PE;
    }
}

void I2C1_ER_IRQHandler(void) __attribute__((interrupt));
void I2C1_ER_IRQHandler(void)
{
    uint16_t errors = I2C1->STAR1;
    I2C1->STAR1 &= ~(errors & (I2C_STAR1_BERR | I2C_STAR1_ARLO |
                               I2C_STAR1_AF | I2C_STAR1_OVR));
}

int main(void)
{
    SystemInit();
    funGpioInitAll();

    adc_init();
    sample_controls();
    i2c_init();

    for (;;) {
        /* Atomic byte writes let I2C return a coherent previous or current
           sample without blocking or stretching the bus. */
        sample_controls();
        Delay_Ms(1);
    }
}
