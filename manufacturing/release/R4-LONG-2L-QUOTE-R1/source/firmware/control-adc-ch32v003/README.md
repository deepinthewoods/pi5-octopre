# CH32V003 control ADC firmware

The LONG_2L board uses two CH32V003F4P6 controllers as inexpensive,
ratiometric eight-channel control ADCs. Both run this same image. PC0 is tied
low on `U_CONTROL_ADC1` and high on `U_CONTROL_ADC2`, selecting I2C address
`0x48` or `0x49` at boot.

The wire protocol matches the ADS7830 access used by the existing Pi software:

1. Write one ADS7830 single-ended command byte.
2. Issue a repeated START.
3. Read one byte from the same address.

The MCU samples at 10 bits and returns the upper 8 bits. Each control therefore
has four raw ADC counts per returned step, comfortably exceeding the requested
approximately seven-bit usable accuracy. Four on-board filter arrays retain
the existing 100 nF-per-wiper smoothing. The firmware runs from the internal
24 MHz oscillator with the PLL disabled; the extra 48 MHz switching activity
is unnecessary for human-rate controls.

## Build and program

Clone [ch32fun](https://github.com/cnlohr/ch32fun) at a reviewed revision, then:

```sh
make CH32FUN=/absolute/path/to/ch32fun/ch32fun
python3 test_protocol.py
```

Program each fitted device with a WCH-LinkE or minichlink-compatible probe.
Connect `TP_CTRL_ADC_3V3`, `TP_CTRL_ADC_GND`, and the applicable
`TP_CTRL_ADC1_SWIO` or `TP_CTRL_ADC2_SWIO` pad. The generated `.hex` and `.bin`
are identical for both devices.

The PCBA quote intentionally includes blank MCUs; flashing is a post-assembly
operation unless a programming service is separately arranged. Validate both
addresses with `i2cdetect`, then read every control endpoint before production.
