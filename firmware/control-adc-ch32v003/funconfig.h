#ifndef _FUNCONFIG_H
#define _FUNCONFIG_H

/* Production firmware has no debug UART/printf dependency. */
#define FUNCONF_DEBUG 0

/*
 * The controls are human-rate inputs.  Run directly from the 24 MHz HSI
 * instead of enabling the 48 MHz PLL: this leaves ample ADC/I2C headroom
 * while reducing unnecessary digital switching beside the audio circuits.
 */
#define FUNCONF_USE_PLL 0

#endif
