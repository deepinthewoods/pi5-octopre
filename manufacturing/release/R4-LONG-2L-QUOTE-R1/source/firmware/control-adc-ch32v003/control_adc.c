/*
 * Low-cost control ADC for the LONG_2L audio carrier.
 *
 * Copyright (c) 2026 pi-hat contributors
 * SPDX-License-Identifier: MIT
 *
 * This firmware makes one CH32V003F4P6 look like one ADS7830 for the subset
 * used by the Raspberry Pi application: write one single-ended command byte,
 * issue a repeated START, then read one 8-bit conversion result.
 */

#include "ch32fun.h"
#include <stdint.h>

static volatile uint8_t last_command = 0x84;
static volatile uint8_t samples[8];

/* ADS7830 Table 2 single-ended selection is 0,2,4,6,1,3,5,7. */
static inline uint8_t command_to_channel(uint8_t command)
{
    uint8_t selection = (command >> 4) & 7;
    return ((selection << 1) & 6) | (selection >> 2);
}

static void adc_init(void)
{
    RCC->CFGR0 = (RCC->CFGR0 & ~RCC_ADCPRE) | RCC_ADCPRE_DIV8;
    RCC->APB2PCENR |= RCC_APB2Periph_GPIOA | RCC_APB2Periph_GPIOC |
                      RCC_APB2Periph_GPIOD | RCC_APB2Periph_ADC1;

    /* A0/A1 on PA2/PA1, A2 on PC4, A3..A7 on PD2/3/5/6/4. */
    funPinMode(PA2, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PA1, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PC4, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD2, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD3, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD5, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD6, GPIO_CFGLR_IN_ANALOG);
    funPinMode(PD4, GPIO_CFGLR_IN_ANALOG);

    RCC->APB2PRSTR |= RCC_APB2Periph_ADC1;
    RCC->APB2PRSTR &= ~RCC_APB2Periph_ADC1;
    ADC1->RSQR1 = 0;
    ADC1->RSQR2 = 0;
    ADC1->RSQR3 = 0;
    /* Long acquisition time is intentional for pot wipers behind 100 nF. */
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

static inline uint8_t current_result(void)
{
    /* The Pi uses single-ended commands.  Return a benign zero for a malformed
       differential command instead of silently choosing a different input. */
    if (!(last_command & 0x80)) {
        return 0;
    }
    return samples[command_to_channel(last_command)];
}

static void i2c_init(uint8_t address)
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
    I2C1->OADDR1 = (uint16_t)address << 1;
    I2C1->OADDR2 = 0;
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
        if (status2 & I2C_STAR2_TRA) {
            I2C1->DATAR = current_result();
        }
    }
    if (status1 & I2C_STAR1_RXNE) {
        last_command = (uint8_t)I2C1->DATAR;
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

    /* PC0 is hard-strapped low on ADC1 and high on ADC2. */
    funPinMode(PC0, GPIO_CFGLR_IN_FLOAT);
    uint8_t address = funDigitalRead(PC0) ? 0x49 : 0x48;

    adc_init();
    for (uint8_t channel = 0; channel < 8; ++channel) {
        samples[channel] = (uint8_t)(adc_read(channel) >> 2);
    }
    i2c_init(address);

    for (;;) {
        /* Atomic byte writes let the interrupt return a coherent previous or
           current sample without ever blocking or stretching the I2C bus. */
        for (uint8_t channel = 0; channel < 8; ++channel) {
            samples[channel] = (uint8_t)(adc_read(channel) >> 2);
        }
        Delay_Ms(1);
    }
}
