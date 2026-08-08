# CH32V003 control ADC firmware

The four-layer HAT uses one CH32V003F4P6 and two 74HC4051 analog multiplexers
as an inexpensive 16-channel, ratiometric control ADC. The MCU samples both
multiplexer common pins at each selector setting and answers on two I2C slave
addresses: controls 1-8 at `0x48` and controls 9-16 at `0x49`.

The wire protocol matches the ADS7830 access used by the existing Pi software:

1. Write one ADS7830 single-ended command byte.
2. Issue a repeated START.
3. Read one byte from the same address.

The MCU samples at 10 bits and returns the upper 8 bits. Each control therefore
has four raw ADC counts per returned step, comfortably exceeding the requested
approximately seven-bit usable accuracy. Four on-board filter arrays retain
the existing 100 nF-per-wiper smoothing. The firmware runs from the internal
24 MHz oscillator with the PLL disabled; 48 MHz switching is unnecessary for
human-rate controls.

## Build and program

Clone [ch32fun](https://github.com/cnlohr/ch32fun) at a reviewed revision, then:

```sh
make CH32FUN=/absolute/path/to/ch32fun/ch32fun
python3 test_protocol.py
```

Program the fitted device with a WCH-LinkE or minichlink-compatible probe using
`TP_CTRL_ADC_3V3`, `TP_CTRL_ADC_GND`, and `TP_CTRL_ADC_SWIO`.

The PCBA quote intentionally includes a blank MCU; flashing is a post-assembly
operation unless a programming service is separately arranged. Validate both
addresses with `i2cdetect`, then read every control endpoint before production.
