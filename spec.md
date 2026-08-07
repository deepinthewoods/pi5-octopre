# Raspberry Pi 5 8-Channel Guitar Preamp HAT — Definitive Specification

**Version 1.3 / PCB R4 — 6 August 2026**

**Status:** Design specification for schematic capture, PCB layout, firmware, Linux integration, and prototype acceptance.

This document supersedes the architecture in `definitive_spec.md` for new work. The old specification remains the historical reference and is not modified.

The words **must**, **should**, and **may** are normative:

- **Must** identifies a requirement needed for compatibility or acceptance.
- **Should** identifies the preferred implementation unless schematic review finds a concrete reason to change it.
- **May** identifies an optional feature.

---

## 1. Product Definition

The product is an eight-input, two-output Raspberry Pi sound card for independent per-string guitar pickups. It consists of two PCBs:

1. **AFE board** — eight high-impedance, unity-gain pickup buffers powered by an external nominal 9 V source.
2. **HAT board** — four ES8388 stereo codecs, Raspberry Pi 5 interface, clocking, control, stereo headphone output, and stereo line output.

The Raspberry Pi performs all DSP. There are no ESP32 processors, slave processor sockets, routing multiplexers, battery charger, active footswitch electronics, or board-level synthesizer functions. R3 added passive per-channel clean outputs, an active phase-correct mono sum on the AFE, six protected footswitch GPIOs, and 16 firmware control inputs. R4 adds eight software-selectable alternate codec inputs: six mono line-input breakouts and two mono plug-in-power microphone breakouts.

### 1.1 Required operating modes

| Mode | Required behavior |
|---|---|
| Linux capture | One ALSA device exposes eight simultaneous, phase-aligned input channels |
| Linux playback | The same ALSA device exposes one stereo playback stream |
| Linux full duplex | Eight-channel capture and stereo playback operate concurrently |
| Bare metal | Software can use the identical clocks, lane mapping, and codec configuration without Linux |

### 1.2 Fixed v1 audio format

| Parameter | Value |
|---|---|
| Sample rate | 48,000 samples/s |
| Converter resolution | 24 bits |
| Serial slot width | 32 bits per left/right slot |
| Serial format | Standard I2S, MSB first, one-bit data delay |
| BCLK | 3.072 MHz, 64 × Fs |
| LRCK | 48 kHz |
| MCLK | 12.288 MHz, 256 × Fs |
| Capture channels | 8 |
| Playback channels | 2 |
| ALSA sample format | `S24_LE` in a 32-bit container |

Supporting additional sample rates or formats is outside v1 scope. A driver may expose `S16_LE` later, but 48 kHz `S24_LE` is the required and tested format.

### 1.3 Compatibility boundary

The HAT supports **Raspberry Pi 5 only**. Raspberry Pi 4 and earlier expose only one stereo I2S receive lane and cannot directly receive all four ES8388 data streams. Raspberry Pi 5 RP1 exposes four receive lanes on its clock-consumer I2S instance.

Raspberry Pi documentation also states that Pi SBCs do not output an audio MCLK and do not support TDM. This design therefore uses four normal stereo I2S lanes and generates its clock tree on the HAT.

References:

- [Using the I2S peripherals on Raspberry Pi SBCs](https://pip-assets.raspberrypi.com/categories/1259-audio-camera-and-display/documents/RP-009699-WP-1-Using%20the%20I2S%20peripherals%20on%20Raspberry%20Pi%20SBCs.pdf)
- [RP1 peripherals specification](https://datasheets.raspberrypi.com/rp1/rp1-peripherals.pdf)

---

## 2. System Architecture

```text
Pickup inputs 1–8
       |
       v
AFE board, external 9 V
  AC coupling -> 1 MOhm bias -> unity FET buffer -> isolation/coupling
       |
       |  coincident 2x10 stack header/socket (straight ribbon optional)
       v
Raspberry Pi 5 HAT
  passive input RC -> 4x ES8388 stereo ADC
       |
       |  four parallel stereo I2S receive lanes
       v
Raspberry Pi 5 RP1 I2S1 -> Linux ALSA or bare-metal DSP
       |
       |  one stereo I2S transmit lane
       v
ES8388 #1 DAC -> headphone output + line output
```

### 2.1 Board summary

| Board | Layers | Target outline | Primary components | Power source |
|---|---:|---:|---|---|
| AFE | 4 | Raspberry Pi plan size, 85 × 56 mm | 2 × TL074H quad op-amp | External 6–10 V nominal-9-V source |
| HAT | 6 | Standard HAT, 65 × 56 mm | 4 × ES8388, I2C mux, oscillator, LDO, EEPROM | Raspberry Pi header only |

The AFE and HAT must share signal ground through the inter-board cable. No positive supply rail crosses between the boards.

### 2.2 Channel order

Channel order is fixed throughout the design:

| Physical input | Codec | Codec channel | RP1 lane | ALSA capture channel |
|---:|---|---|---|---:|
| 1 | ES8388 #1 | Left | SDI0 / GPIO20 | 1 |
| 2 | ES8388 #1 | Right | SDI0 / GPIO20 | 2 |
| 3 | ES8388 #2 | Left | SDI1 / GPIO22 | 3 |
| 4 | ES8388 #2 | Right | SDI1 / GPIO22 | 4 |
| 5 | ES8388 #3 | Left | SDI2 / GPIO24 | 5 |
| 6 | ES8388 #3 | Right | SDI2 / GPIO24 | 6 |
| 7 | ES8388 #4 | Left | SDI3 / GPIO26 | 7 |
| 8 | ES8388 #4 | Right | SDI3 / GPIO26 | 8 |

No software or PCB revision may silently reorder channels. Any unavoidable revision must update the HAT identity, overlay, silkscreen, and this table together.

---

## 3. Power and Grounding

### 3.1 Power-domain rule

The two boards use separate positive supplies and a common ground:

```text
External nominal 9 V ------> AFE op-amps only

Pi 5 V header -> low-noise 3.3 V analog rail -> codec AVDD/PVDD/HPVDD
Pi 3.3 V header -> ferrite-filtered digital rail -> codec DVDD, clock, I2C

AFE AGND ============== stack-connector grounds ============== HAT GND = Pi GND
```

The HAT must not source power to the AFE. The AFE must not source 9 V or any derived positive rail to the HAT. Protection and connector pinout must make a single fault unable to place 9 V on any Raspberry Pi pin.

The recommended AFE source is a 9 V battery or an isolated, low-noise regulated supply. A mains-referenced pedal supply may create an external ground loop and is not part of acceptance testing.

### 3.2 AFE power input

The AFE power input must include:

- A keyed two-pin connector labeled `6–10V` and `GND`.
- Reverse-polarity protection using a P-channel MOSFET or an equivalently low-loss topology.
- Resettable fuse or fusible input element rated for at least twice the expected steady-state current.
- At least 47 uF bulk capacitance after protection.
- 100 nF local decoupling at each TL074H supply pin group.
- A power test point after protection.

The battery clip, charger, power switch, and battery monitor are external and are not fitted to either PCB.

### 3.3 AFE mid-rail reference

`AFE_VREF` is nominally one half of the protected input voltage:

- 10 kOhm / 10 kOhm divider from protected input power to ground.
- 47 uF in parallel with 100 nF from `AFE_VREF` to ground.
- Test point labeled `VREF`.
- No active buffer is required because the FET inputs and eight 1 MOhm bias resistors impose negligible load.

Audio traces must not use `AFE_VREF` as a current-return path. It is a bias reference only.

### 3.4 HAT rails

| Rail | Source | Loads | Requirements |
|---|---|---|---|
| `PI_5V` | Pi physical pins 2 and 4 | Analog LDO input | Input fuse or current-limiting element; bulk and high-frequency bypass |
| `CODEC_3V3_A` | 3.3 V low-noise LDO from `PI_5V` | AVDD, PVDD, HPVDD of all codecs | At least 150 mA continuous capacity, low noise, high PSRR |
| `PI_3V3` | Pi physical pins 1 and 17 | Digital filter input | Must remain within Pi header current budget |
| `CODEC_3V3_D` | Ferrite-filtered `PI_3V3` | Codec DVDD, oscillator, I2C mux | Local bulk capacitor and per-device 100 nF bypass |

The preferred analog LDO is LP5907MFX-3.3/NOPB, LCSC C80670, or a footprint-compatible part that meets the same 250 mA, noise, PSRR, dropout, and capacitor-stability requirements. Part availability must be rechecked at BOM freeze.

### 3.5 Ground strategy

Both boards use one ground net. The design must not reproduce the old split AGND/DGND planes, moat, or ferrite-bead ground bridge.

- HAT layer 2 must be an uninterrupted ground plane.
- Digital and analog circuits are separated by placement and routing, not by cutting the ground plane.
- Codec exposed pads connect to ground with a local thermal-via array.
- Every codec decoupling capacitor returns to ground beside its associated supply pin.
- I2S traces run over continuous ground with no plane gaps.
- The AFE bottom layer should remain a ground pour except where short signal routes require clearance.
- High-impedance pickup nodes must be short, guarded by ground where practical, and kept away from the power input and stack-connector output bundle.

---

## 4. Analog Front-End Board

### 4.1 Input connectors

The AFE provides one compact 2 x 8, 2.54 mm pickup-input block (`J9`):

| Odd pin | Net | Even pin | Net |
|---:|---|---:|---|
| 1 | Pickup 1 | 2 | Ground |
| 3 | Pickup 2 | 4 | Ground |
| 5 | Pickup 3 | 6 | Ground |
| 7 | Pickup 4 | 8 | Ground |
| 9 | Pickup 5 | 10 | Ground |
| 11 | Pickup 6 | 12 | Ground |
| 13 | Pickup 7 | 14 | Ground |
| 15 | Pickup 8 | 16 | Ground |

Pin 1 must be square on the footprint. Silkscreen must show channel order and the ground column.

### 4.2 Optional six-channel RJ45 pickup breakout

The AFE has no onboard RJ45 footprint. `J_RJ45_BREAKOUT` (generated reference `J11`) is a single-row, 2.54 mm, eight-pad landing for a separate 34.00 × 27.81 mm RJ45 breakout. It is deliberately DNP in every assembly variant: no socket or header is fitted. If used, customer wiring connects the breakout above the AFE with its jack mouth flush with the AFE edge; its ninth shield terminal is ignored and is not connected to the AFE.

| Breakout header pin | AFE net |
|---:|---|
| 1 | Ground |
| 2 | Pickup 1 signal |
| 3 | Pickup 2 signal |
| 4 | Pickup 3 signal |
| 5 | Pickup 4 signal |
| 6 | Pickup 5 signal |
| 7 | Pickup 6 signal |
| 8 | Ground |

Ground on both end pins makes a reversed unkeyed eight-way header connection electrically safe. Reversal changes only the pickup channel order: channels 1↔6, 2↔5, and 3↔4. The assembled harness must still be labeled **AUDIO ONLY — NOT ETHERNET**. The RJ45 harness and individual headers 1–6 must not be driven simultaneously; channels 7 and 8 always use their individual headers.

### 4.3 Alternate line and microphone inputs

R4 provides six mono line-input signal/ground pairs on the edge-mounted 2 x 6 `J2` header. Two PJ-313E-8A CTIA sockets (`J5`/`J7`, LCSC C145815) accept mono computer or replacement-headset microphones. The CTIA sleeve is microphone signal plus plug-in power, ring 2 is ground, and tip/ring 1 are unused and isolated. Separate 1 x 3 solder-hole breakouts (`J4`/`J6`) expose `MIC`, `PIP`, and `GND` so a different socket or cable can be hand-wired. Each microphone input receives 3.3 V plug-in power through 2.2 kOhm and a normally closed solder jumper. Plug-in power is enabled as manufactured; cut the jumper trace to disable it and bridge the pads with solder to restore it.

A local 3.3 V LP2985 supply powers both microphone bias outputs. Two four-channel low-capacitance ESD arrays protect all eight alternate signal inputs. The two CTIA sockets open through the AFE's upper-right edge; the parallel solder holes preserve support for custom panel or harness connectors.

### 4.4 Per-channel buffer circuit

Each of the eight channels uses one section of a TL074H. U1 handles channels 1–4 and U2 handles channels 5–8.

```text
Pickup signal
  -> optional 1 kOhm protection resistor / ESD footprints
  -> 22 nF C0G input coupling capacitor
  -> node biased to AFE_VREF by 1 MOhm
  -> TL074H unity-gain voltage follower
  -> 100 Ohm output-isolation resistor
  -> 10 uF polarized audio coupling capacitor
  -> SIG_CHn to stack connector
```

Normative details:

- The 10 uF capacitor positive terminal faces the op-amp.
- A DNP 1 MOhm discharge-resistor footprint may be provided on the post-capacitor side for pop testing; it is not fitted by default.
- No analog gain trimmer or fixed gain stage is fitted.
- No active Sallen–Key filter is fitted.
- Gain is set in the codec under software control.
- Input protection footprints may be DNP in the first prototype, but must not add enough capacitance to load a passive pickup.
- The TL074H must operate as a stable unity-gain follower over the full 6–10 V input range.

The preferred op-amp is TL074HIDR in SOIC-14, LCSC C2878713. Unlike the legacy NE5532, it is specified for a total supply down to 4.5 V and has FET inputs suitable for a 1 MOhm pickup interface.

References:

- [TI TL074H product page](https://www.ti.com/product/TL074H)
- [LCSC TL074HIDR, C2878713](https://www.lcsc.com/product-detail/C2878713.html)

### 4.5 AFE-to-HAT connector

The primary inter-board connection is a 2 × 10, 2.54 mm direct stack: a top-side male header on the HAT and an underside socket on the AFE occupy exactly coincident coordinates. Both boards use the same logical pin numbering. A straight-through keyed ribbon assembly may be used instead when the boards are not stacked.

| Pin | Net | Pin | Net |
|---:|---|---:|---|
| 1 | SIG_CH1 | 2 | ALT_CH1 |
| 3 | SIG_CH2 | 4 | ALT_CH2 |
| 5 | SIG_CH3 | 6 | ALT_CH3 |
| 7 | SIG_CH4 | 8 | ALT_CH4 |
| 9 | SIG_CH5 | 10 | ALT_CH5 |
| 11 | SIG_CH6 | 12 | ALT_CH6 |
| 13 | SIG_CH7 | 14 | ALT_CH7 microphone |
| 15 | SIG_CH8 | 16 | ALT_CH8 microphone |
| 17 | GND | 18 | GND |
| 19 | GND | 20 | GND |

No power pin is present. A ribbon cable, when fitted, must be straight-through and keyed. R4 AFE and HAT boards form a matched pair because pins 2–16 changed from ground returns to alternate audio signals; do not mate either R4 board to an earlier revision.

### 4.6 Standalone clean and mono outputs

The AFE exposes all eight ground-referenced, AC-coupled `SIG_CHn` signals on a 2×5 header, with two ground pins. A separate two-pin header provides mono plus ground. The mono output is an active sum of all eight pre-coupling buffer outputs: eight 100 kOhm input resistors feed a TL072H inverting stage with 10 kOhm feedback, and its second section restores polarity at unity gain. A 100 Ohm isolator, 10 uF coupling capacitor, and 100 kOhm discharge resistor form the output. At equal inputs each channel contributes nominally 0.1 gain, preventing ordinary coherent sums from clipping the 9 V-powered stage.

---

## 5. Raspberry Pi HAT Board

### 5.1 Mechanical requirements

- Standard Raspberry Pi HAT outline: nominal 65 × 56 mm.
- Standard four mounting holes and 40-pin stacking-header location.
- No component may foul the Pi 5 active cooler envelope selected for the prototype.
- Headphone and line jacks must face the short edge opposite the Pi USB/Ethernet connectors. The AFE stack connector and user-accessible controls must remain reachable at board edges.
- The Pi USB-C, HDMI, Ethernet, USB, fan, and microSD access must remain usable.
- The HAT must include a clearly marked pin-1 indicator and board revision.
- No camera/display ribbon-access cutout is required in the HAT PCB.

The 85 × 56 mm AFE aligns with the Pi outline and overhangs the HAT over the Pi USB/Ethernet end. Its remote pickup RJ45 breakout overhangs an AFE edge rather than occupying PCB area.

### 5.2 Codec inventory

Four ES8388 codecs provide eight ADC channels. Codec #1 also provides stereo DAC playback.

| Codec | Capture inputs | I2S data output | DAC state | Clock role |
|---|---|---|---|---|
| U_CODEC1 | CH1 / CH2 | `ADC_SD0` | Enabled | BCLK/LRCK master |
| U_CODEC2 | CH3 / CH4 | `ADC_SD1` | Powered down | Slave |
| U_CODEC3 | CH5 / CH6 | `ADC_SD2` | Powered down | Slave |
| U_CODEC4 | CH7 / CH8 | `ADC_SD3` | Powered down | Slave |

Use ES8388 QFN-28-EP, JLCPCB/LCSC C365736. The exposed pad footprint and solder-paste aperture must follow the manufacturer recommendation and JLCPCB assembly rules.

References:

- [JLCPCB ES8388, C365736](https://jlcpcb.com/partdetail/ES8388/C365736)
- [Upstream Linux ES8328/ES8388 device-tree binding](https://raw.githubusercontent.com/torvalds/linux/master/Documentation/devicetree/bindings/sound/everest%2Ces8328.yaml)

### 5.3 Analog inputs

Each `SIG_CHn` from the AFE stack connector feeds one codec `LIN1` or `RIN1` input through the ES8388 data-sheet-recommended line-input network.

Each corresponding `ALT_CHn` feeds that codec's `LIN2` or `RIN2` input through a 1 uF AC-coupling capacitor, 1 kOhm series resistor, and 3.3 nF C0G RF shunt. Codec register programming selects input 1 or input 2 independently for each stereo codec pair. This selection changes the source for the existing eight ADC channels; it does not add simultaneous capture channels.

The network must include:

- 1 kOhm series resistance close to the codec.
- 3.3 nF C0G shunt capacitor or an equivalent approximately 48 kHz passive pole.
- The codec data-sheet-recommended local bias and decoupling components.
- DNP footprints for small gain or pole adjustments discovered during prototype characterization.

The 10 uF capacitor on the AFE is the channel's series input-coupling capacitor; do not fit a second bulk series capacitor on the HAT. The codec input establishes its own DC operating point on the HAT side of that capacitor.

Firmware must select `LIN1`/`RIN1` by default so an unconnected alternate header cannot become an active floating input.

### 5.4 Master clock and audio clock tree

An active 3.3 V CMOS oscillator generates 12.288 MHz continuously while the HAT is powered. The initial preferred part is 7N12288G33YC, LCSC C252357; an alternate is allowed only if it is 3.3 V CMOS, 12.288 MHz, at least ±50 ppm, and footprint-compatible or deliberately respun.

Clock topology:

```text
12.288 MHz oscillator
  +-- 33 Ohm --> codec #1 MCLK
  +-- 33 Ohm --> codec #2 MCLK
  +-- 33 Ohm --> codec #3 MCLK
  +-- 33 Ohm --> codec #4 MCLK

codec #1 BCLK output -- 22–33 Ohm source termination --> Pi GPIO18 + codecs #2–#4 BCLK
codec #1 LRCK output -- 22–33 Ohm source termination --> Pi GPIO19 + codecs #2–#4 LRCK
```

Requirements:

- Codec #1 derives BCLK and LRCK from MCLK in I2S master mode.
- Codecs #2–#4 consume MCLK, BCLK, and LRCK in slave mode.
- RP1 uses I2S1 in clock-consumer mode.
- MCLK branches must be short and length-balanced within reasonable HAT geometry.
- BCLK and LRCK must route over continuous ground and must not pass through analog input areas.
- Provide labeled test points for MCLK, BCLK, LRCK, and each ADC data lane.

This arrangement prevents drift between an unrelated oscillator and Pi-generated frame clocks.

### 5.5 Raspberry Pi GPIO assignment

| Physical pin | GPIO | RP1 function | Direction at Pi | HAT net |
|---:|---:|---|---|---|
| 12 | 18 | I2S1_SCLK | Input | BCLK from codec #1 |
| 35 | 19 | I2S1_WS | Input | LRCK from codec #1 |
| 38 | 20 | I2S1_SDI0 | Input | ADC_SD0, channels 1–2 |
| 40 | 21 | I2S1_SDO0 | Output | DAC_SD, stereo playback |
| 15 | 22 | I2S1_SDI1 | Input | ADC_SD1, channels 3–4 |
| 16 | 23 | I2S1_SDO1 | Unused | No connect |
| 18 | 24 | I2S1_SDI2 | Input | ADC_SD2, channels 5–6 |
| 22 | 25 | I2S1_SDO2 | Unused | No connect |
| 37 | 26 | I2S1_SDI3 | Input | ADC_SD3, channels 7–8 |
| 13 | 27 | I2S1_SDO3 | Unused | No connect |
| 3 | 2 | I2C1 SDA | Bidirectional | Codec-control bus |
| 5 | 3 | I2C1 SCL | Output | Codec-control bus |
| 27 | 0 | ID_SD | Bidirectional | HAT EEPROM only |
| 28 | 1 | ID_SC | Output | HAT EEPROM only |

GPIO23, GPIO25, and GPIO27 must not be connected to codec inputs merely for routing convenience. They remain unconnected audio outputs and may not be reassigned by the overlay while I2S1 uses the full GPIO18–27 pin group.

### 5.6 Passive footswitch breakout

An underside 1 × 8, 2.54 mm connector accepts a separate RJ45 breakout for passive footswitch contacts. Each GPIO has a 1 kOhm series resistor at the HAT. Software must configure the GPIOs as inputs with suitable pull-ups and must never drive an externally grounded switch as an output.

| Breakout pin | HAT signal | Pi physical pin |
|---:|---|---:|
| 1 | 3.3 V | 1 / 17 rail |
| 2 | GPIO5 through 1 kOhm | 29 |
| 3 | GPIO6 through 1 kOhm | 31 |
| 4 | GPIO12 through 1 kOhm | 32 |
| 5 | GPIO13 through 1 kOhm | 33 |
| 6 | GPIO16 through 1 kOhm | 36 |
| 7 | GPIO17 through 1 kOhm | 11 |
| 8 | Ground | ground rail |

The connector is mounted below the HAT at its lower edge so the fitted RJ45 breakout projects outside the three-board stack. It is a control connector, not Ethernet, and must not be attached to network equipment.

### 5.7 Analog controller inputs

Two ADS7830 8-bit ADCs on the root I2C bus provide 16 analog controller inputs at addresses 0x48 and 0x49. A 2×10 header uses pins 1–2 for filtered 3.3 V, pins 3–18 for controls 1–16, and pins 19–20 for ground. Four CA0612KRX7R9BB104 arrays provide one independent 100 nF X7R shunt capacitor per wiper. The inputs are ratiometric and intended for external potentiometers; firmware assigns their functions, including optional headphone level.

### 5.8 Codec control bus

A TCA9548A I2C mux at address 0x70 resolves the ES8388 two-address limitation. The preferred part is TCA9548APWR, LCSC C130026.

| Mux branch | Device | Device address |
|---:|---|---:|
| 0 | ES8388 #1 | 0x10 |
| 1 | ES8388 #2 | 0x10 |
| 2 | ES8388 #3 | 0x10 |
| 3 | ES8388 #4 | 0x10 |
| 4–7 | Unused | — |

All codec address-select pins are strapped for 0x10. Unused mux branches remain unconnected. The root bus and each populated downstream branch require appropriate pull-ups to `CODEC_3V3_D`; duplicate pull-ups must not make the effective resistance lower than the bus can safely drive.

The board must expose SDA and SCL test points on the root bus. Downstream test pads should be provided where space permits.

### 5.9 HAT identity EEPROM

A 3.3 V 24C32-compatible EEPROM at address 0x50 connects only to ID_SD and ID_SC and follows the official Raspberry Pi HAT EEPROM circuit.

The programmed image must contain:

- Product name: `Pi HAT 8x2 Audio`.
- Product version matching the PCB revision.
- Manufacturer and product UUID fields.
- The device-tree overlay needed to instantiate the card, or the metadata required by the chosen installation package.
- Write protection after production programming, with a service pad or jumper to re-enable writing.

The EEPROM is not part of the runtime codec-control bus.

### 5.10 Headphone output

Codec #1 `LOUT1` and `ROUT1` provide the stereo headphone path:

```text
LOUT1/ROUT1 -> 47 uF AC-coupling capacitors
             -> optional 22 Ohm output resistors
             -> 3.5 mm TRS headphone jack
```

Requirements:

- Fit PJ-313D-6A (LCSC C95463) at J4; DNP J5 provides parallel `L/R/GND`
  solder holes for a custom socket.
- Tip = left, ring = right, sleeve = ground.
- Capacitor polarity must follow the codec output common-mode voltage.
- Add 100 kOhm discharge resistors on the connector side to reduce pops.
- Codec soft mute must be asserted during startup, shutdown, and sample-clock changes.
- Headphone level is controlled by the ES8388 DAC/output registers; no physical audio potentiometer is fitted.
- The first prototype must be tested with 32, 80, and 300 Ohm loads.
- The silkscreen must identify the jack as `HEADPHONES`.

### 5.11 Line output

Codec #1 `LOUT2` and `ROUT2` provide fixed-level stereo line output:

```text
LOUT2/ROUT2 -> 10 uF AC-coupling capacitors
             -> 100 Ohm series resistors
             -> 100 kOhm discharge resistors
             -> 3.5 mm TRS line jack
```

Fit PJ-313D-6A (LCSC C95463) at J6; DNP J7 provides parallel `L/R/GND`
solder holes for a custom socket. Tip = left, ring = right, and sleeve = ground.
The silkscreen must identify the jack as `LINE OUT`. The line path has no
analog volume control; ALSA playback volume may attenuate it digitally.

### 5.12 Unused codec functions

- DACs in codecs #2–#4 are powered down in software.
- Their DAC data inputs are held at a defined logic level through 10 kOhm resistors.
- Microphone bias outputs are disabled.
- Unused analog pins follow the data-sheet termination recommendation.
- No analog bypass path from ADC input to DAC output is enabled by default.

---

## 6. Linux Sound-Card Integration

### 6.1 User-visible interface

The installable software package must expose one ALSA card named `pi-hat-8x2`.

| PCM direction | Channels | Rate | Format |
|---|---:|---:|---|
| Capture | 8 | 48 kHz | S24_LE |
| Playback | 2 | 48 kHz | S24_LE |

Example acceptance commands:

```sh
arecord -D hw:pi-hat-8x2 -c 8 -r 48000 -f S24_LE capture.wav
aplay   -D hw:pi-hat-8x2 -c 2 -r 48000 -f S24_LE playback.wav
```

The final ALSA identifier may be shortened by ALSA naming limits, but installation documentation must state the actual identifier.

### 6.2 Software components

Linux support consists of:

1. The upstream `snd-soc-es8328` / ES8388 codec driver.
2. The upstream `i2c-mux-pca954x` driver for TCA9548A.
3. A device-tree overlay named `pi-hat-8x2`.
4. A small board-specific ASoC machine driver that aggregates four stereo codec DAIs onto the four RP1 lanes.
5. HAT EEPROM data and an installation package for Raspberry Pi OS.

The implementation must not present four unrelated stereo capture cards. Userspace must see one phase-aligned eight-channel capture stream.

### 6.3 Device-tree overlay requirements

The overlay must describe:

- RP1 I2S1 clock-consumer instance enabled on GPIO18–27.
- All four receive lanes and transmit lane 0.
- Fixed 12.288 MHz clock source.
- Analog and digital regulators.
- TCA9548A on I2C1 and one ES8388 child on each of branches 0–3.
- Codec supplies and MCLK connection.
- Headphone, line-output, and input audio routes.
- HAT card node bound to the machine driver.

The overlay must disable no unrelated Pi interface beyond the GPIOs reserved by this specification.

### 6.4 Machine-driver requirements

The machine driver must:

- Bind the RP1 CPU DAI to all four ES8388 DAIs.
- Expose eight ordered capture channels and two playback channels.
- Configure 48 kHz, I2S, 24-bit data, and 32-bit slots.
- Configure codec #1 as clock provider and codecs #2–#4 plus RP1 as clock consumers.
- Route playback only to codec #1.
- Prefix duplicate mixer controls with `CH1-2`, `CH3-4`, `CH5-6`, and `CH7-8`.
- Prevent incompatible sample-rate or format negotiation.
- Support simultaneous capture and playback without restarting the shared clocks.
- Mute playback before clock stop or codec power-down.

### 6.5 Codec startup sequence

The required logical order is:

1. Enable HAT rails and wait for them to settle.
2. Confirm the 12.288 MHz oscillator.
3. Reset all four codecs through their control registers.
4. Configure codecs #2–#4 as 48 kHz, 24-bit I2S clock consumers with ADCs enabled and DACs disabled.
5. Configure codec #1 ADC and DAC paths while its output remains muted.
6. Configure codec #1 as BCLK/LRCK provider and start the audio clocks.
7. Start RP1 DMA.
8. Remove ADC digital mute, then remove DAC mute with a controlled ramp.

Shutdown reverses the user-audible portion: mute DAC, stop DMA, stop clocks, then power down codec blocks.

### 6.6 Installation target

The v1 target is an installable Raspberry Pi OS package, not immediate inclusion in an unmodified stock kernel. The package must contain:

- Compatible kernel module or DKMS source where required.
- Compiled overlay and source DTS.
- HAT EEPROM image/tooling.
- Installation and removal scripts.
- A README covering `config.txt`, ALSA enumeration, channel order, and test commands.

The code should follow upstream conventions so it can be cleaned up for later submission, but upstream acceptance is not a v1 release gate.

---

## 7. Bare-Metal Interface Contract

Bare-metal software uses the same physical configuration as Linux:

- RP1 I2S1 in clock-consumer, four-lane, bidirectional mode.
- GPIO18–27 in the I2S1 alternate function.
- 48 kHz frames, 64 BCLK periods per stereo frame.
- Four simultaneous RX lane words per left/right slot.
- TX lane 0 supplies stereo DAC samples.
- I2C1 controls TCA9548A and the four codecs.

Each captured sample is signed 24-bit two's-complement data transported in a 32-bit software word. Software must confirm bit alignment with a known test tone rather than assuming the DMA word shift.

The driver initialization must follow Section 6.5. It must treat loss of BCLK/LRCK as a fatal stream condition, mute playback, reset DMA, and restart all lanes together. Restarting a single lane independently is not allowed because it can break channel alignment.

---

## 8. PCB Layout Requirements

### 8.1 HAT stackup

| Layer | Primary use |
|---|---|
| F.Cu | Components and short signal routing |
| In1.Cu | Continuous ground plane |
| In2.Cu | Secondary signal routing referenced to In1 |
| In3.Cu | Secondary signal routing referenced to In4 |
| In4.Cu | Continuous ground plane |
| B.Cu | Secondary signal routing and ground fill |

### 8.2 Placement order

From the stack connector toward the Pi header, place circuitry in this order where geometry permits:

1. Input connector and passive input networks.
2. ES8388 analog pins and analog decoupling.
3. Codec digital pins, oscillator, and I2C mux.
4. Raspberry Pi header and digital routing.

Headphone and line output parts remain near their edge connectors and codec #1. Keep their traces away from BCLK, MCLK, the oscillator, and Pi switching regulators.

### 8.3 Routing constraints

- Route BCLK, LRCK, MCLK, and ADC data as controlled, short single-ended traces over continuous ground.
- Put source termination resistors at the driving pin, not at the receiver.
- Do not route MCLK parallel to high-impedance analog input traces.
- Keep codec analog input networks symmetrical within each stereo pair.
- Keep the four ADC data paths similar in topology; exact length matching is not required at 3.072 MHz.
- Do not place vias between a codec supply pin and its 100 nF bypass capacitor.
- Use multiple ground vias beside every clock-layer transition and every exposed-pad device.
- Keep headphone return current out of codec input and reference-current paths by placement and local routing.
- Provide accessible test points without creating long clock stubs.

### 8.4 AFE layout

- Use four copper layers: F/B signal and ground fill, In1 solid ground, and In2 secondary signal routing with ground fill.
- Place each input connector, coupling capacitor, bias resistor, and op-amp input close together.
- Keep the buffer output side physically separate from high-impedance input nodes.
- Use ground guard copper around input nodes without adding excessive parasitic capacitance.
- Route each channel directly to its corresponding stack-connector pin without crossing channel order.
- Keep the 9 V protection and bulk capacitor away from inputs 1 and 8.
- Provide test points for protected 9 V, VREF, and all eight buffered outputs.

---

## 9. JLCPCB Manufacturing Requirements

### 9.1 Assembly policy

- JLCPCB supplies and assembles all practical SMD parts.
- Place SMD parts on the top side unless a documented density problem requires two-sided assembly.
- Use 0603 passives by default for prototype rework and probe access.
- Use JLCPCB Basic parts for generic resistors and ceramic capacitors where voltage, dielectric, tolerance, and noise requirements permit.
- Audio-path C0G capacitors, codecs, op-amps, oscillator, mux, EEPROM, and low-noise regulator may be Extended parts.
- All substitutions require electrical review; JLCPCB's automated “similar part” choice must not be accepted blindly.

### 9.2 Initial key-part list

| Qty | Function | Preferred part | LCSC/JLCPCB code | Assembly |
|---:|---|---|---|---|
| 4 | Stereo ADC/DAC codec | ES8388 | C365736 | JLCPCB SMT |
| 2 | Quad FET-input buffer | TL074HIDR | C2878713 | JLCPCB SMT |
| 1 | 8-channel I2C mux | TCA9548APWR | C130026 | JLCPCB SMT |
| 1 | Low-noise 3.3 V analog LDO | LP5907MFX-3.3/NOPB | C80670 | JLCPCB SMT |
| 1 | 12.288 MHz oscillator | 7N12288G33YC | C252357 | JLCPCB SMT |
| 1 | HAT EEPROM | 24C32-compatible, 3.3 V | Select at BOM freeze | JLCPCB SMT |
| 2 | RJ45 adapter connection | 1×8, 2.54 mm header/socket | Select to breakout | Hand solder |
| 2 | Board interconnect | 2×10 stack header/socket | Select to footprint | Hand solder |
| 6 | Footswitch GPIO protection | 1 kOhm, 0603 | Generic | JLCPCB SMT |
| 2 | 8-channel controller ADC | ADS7830IPWR | C161747 | JLCPCB SMT |
| 4 | Four-element controller filter array | CA0612KRX7R9BB104 | C541605 | JLCPCB SMT |
| 1 | AFE mono sum dual op-amp | TL072HIDR | C4370389 | JLCPCB SMT |
| 1 | Pickup input block | BOOMELE 2.54-2*8PPin | C68234 | JLCPCB THT / hand solder |
| 1 | Alternate line-input block | 2 x 6, 2.54 mm header | Select to footprint | Hand solder |
| 2 | CTIA plug-in-power microphone socket | PJ-313E-8A | C145815 | JLCPCB SMT |
| 2 | Custom microphone wiring landing | 1 x 3, 2.54 mm holes | DNP | Customer wiring |
| 2 | Stereo output jack | PJ-313D-6A | C95463 | JLCPCB SMT |
| 2 | Custom stereo-output wiring landing | 1 x 3, 2.54 mm holes | DNP | Customer wiring |
| 1 | Controller connector | 2×10, 2.54 mm | C3327242 | Assembly-variant dependent |

Stock figures are time-sensitive. Before every PCBA order, verify stock, minimum order, assembly type, package, footprint, temperature range, and authorized manufacturer for every non-generic line.

### 9.3 Fabrication outputs

Each board release must include:

- Gerbers and drill files.
- Fabrication drawing and stackup note.
- BOM with manufacturer part number and LCSC/JLCPCB code.
- CPL/position file using JLCPCB rotation conventions.
- Schematic PDF.
- Assembly drawing showing all DNP and hand-solder parts.
- Pick-and-place origin and board revision on silkscreen.
- HAT EEPROM image for the matching HAT revision.

### 9.4 Inspection

Inspect all ES8388 exposed pads, fine-pitch pins, polarized capacitors, connector pin-1 markings, oscillator orientation, and LDO orientation. The first build should include at least one bare PCB and one assembled PCB for dimensional and footprint checks before committing a larger batch.

---

## 10. Prototype Bring-Up and Acceptance

### 10.1 Unpowered checks

- No short between any positive rail and ground.
- No continuity between external 9 V and Pi 5 V, Pi 3.3 V, or any GPIO.
- Correct channel continuity from each input connector to its codec input.
- Correct direct-stack alignment and, if used, straight-through ribbon orientation.
- RJ45 grounds and channel mapping match Section 4.2.
- Footswitch breakout pinout and all six 1 kOhm series paths match Section 5.6.

### 10.2 Powered rail checks

| Test point | Acceptance |
|---|---|
| AFE protected input | Source voltage minus expected protection drop |
| AFE_VREF | 50% of protected input within ±3% |
| CODEC_3V3_A | 3.3 V within regulator tolerance, no oscillation |
| CODEC_3V3_D | 3.3 V within Pi and filter tolerance |
| MCLK | 12.288 MHz, clean CMOS waveform |
| BCLK | 3.072 MHz after codec #1 initialization |
| LRCK | 48.000 kHz after codec #1 initialization |

Power each board from a current-limited supply during first bring-up.

### 10.3 Digital tests

- Detect TCA9548A at 0x70.
- Detect exactly one ES8388 at 0x10 on each mux branch 0–3.
- Read back all writable configuration registers used by initialization.
- Verify all four ADC lanes toggle with applied input signals.
- Verify left/right word alignment and the I2S one-bit delay.
- Verify all eight channels start on the same sample boundary.

### 10.4 Linux acceptance

- A supported Raspberry Pi OS image boots without kernel errors from the HAT driver.
- `arecord -l` and `aplay -l` show one `pi-hat-8x2` card rather than four stereo cards.
- Eight-channel `S24_LE` capture at 48 kHz runs for at least one hour without XRUNs or lane drift.
- Stereo `S24_LE` playback at 48 kHz runs for at least one hour without XRUNs.
- Full-duplex eight-in/two-out operation runs for at least one hour.
- An impulse applied in order to physical inputs 1–8 appears only on ALSA channels 1–8 in the same order.
- Capture controls have unique channel-pair names and survive stop/start cycles.
- Reboot, cold boot, module reload, and application crash do not leave an audible uncontrolled DAC output.

### 10.5 Analog acceptance targets

Unless the codec data sheet imposes a lower limit, the first prototype should meet:

| Measurement | Target |
|---|---|
| Input impedance | At least 900 kOhm at 1 kHz |
| Capture frequency response | 20 Hz–20 kHz within ±1.5 dB |
| Capture channel crosstalk | At or below -70 dB at 1 kHz |
| Capture noise, shorted input, minimum codec gain | At or below -80 dBFS, 20 Hz–20 kHz |
| Capture THD+N | At or below 0.1% at 1 kHz and -6 dBFS |
| Channel sample skew | 0 samples |
| AFE supply range | Meets functional tests from 6 V through 10 V |
| Line output | Clean stereo output into 10 kOhm or greater |
| Headphone output | Stable with 32, 80, and 300 Ohm loads |

Characterization must record actual clipping level, noise floor, THD+N, frequency response, crosstalk, and output level; these measured values replace estimates in the next specification revision.

### 10.6 Fault and sequencing tests

- Power the HAT with the AFE off: the card must enumerate and capture silence without damage.
- Power the AFE with the Pi off: no Pi rail may rise through an audio input or protection diode.
- Connect and disconnect the AFE cable with both systems off and confirm no connector ambiguity.
- Interrupt and restore MCLK/BCLK during a controlled test: software must mute, report failure, and recover all lanes together.
- Exercise headphone and line startup/shutdown at maximum analog volume and document pop/click performance.

---

## 11. Explicit Removals from the Legacy Design

The following legacy functions are intentionally absent and must not be reintroduced without a new specification revision:

- Master and slave ESP32-S3 modules and all associated GPIO headers.
- ESP32 I2S/TDM forwarding and return buses.
- UART OTA paths and boot/reset controls.
- LiPo cell, MCP73831 charger, USB charging path, and battery monitor.
- AP2114 digital regulator sized for five ESP32 modules.
- NE5532 preamp, gain, anti-alias, summing, and output-buffer stages.
- Eight analog gain trimmers.
- Legacy direct-output and dry-sum circuitry; R3's buffered clean header and fixed active mono sum are the only permitted replacements.
- CD4052 routing matrix and hybrid/wet/dry modes.
- Main A/B audio outputs and the legacy active footswitch subsystem. The R3 passive six-GPIO breakout in Section 5.6 is permitted.
- Split AGND/DGND moat and ferrite-bead ground bridge.

The simplification is deliberate: the two PCBs acquire and reproduce audio; all routing, synthesis, effects, mixing, pitch detection, and user control belong in Raspberry Pi software.

---

## 12. Release Checklist

A hardware revision is ready for prototype order only when all of the following are true:

- Schematic ERC passes with every unused pin deliberately marked.
- PCB DRC passes against the selected JLCPCB process.
- HAT outline, mounting holes, stacking header, cooler, and connector clearances have been checked in 3D.
- Clock-provider and clock-consumer directions agree across codec registers, device tree, and schematic net names.
- Four-lane GPIO mapping agrees across schematic, PCB, overlay, driver, and channel table.
- External 9 V isolation has been reviewed independently.
- BOM stock and exact packages have been verified in the JLCPCB parts library.
- CPL rotations have been visually checked.
- DNP and hand-solder parts are called out in BOM and assembly drawing.
- Test points are accessible with the HAT installed where practical.
- Linux driver and overlay build against the target Raspberry Pi OS kernel.
- The HAT EEPROM image carries the same product and PCB revision.

---

*End of Definitive Specification — Version 1.3*
