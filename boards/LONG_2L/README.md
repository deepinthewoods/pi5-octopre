# R4 long side-mounted carrier — 2 layers

This sibling variant derives from `boards/INTEGRATED_2L` without modifying it.
The finished carrier is 190 x 65 mm.  Its leftmost 85 mm is a detachable AFE;
the bottom-mounted Raspberry Pi socket is vertical at the right edge and the
Pi extends beside, rather than underneath, the carrier.

All fitted SMT parts are on `B.Cu`.  THT connectors are DNP in the assembly
outputs and are fitted manually.  The two 1x20 AFE link footprints form a
hinge pair mirrored about the break. Buffered pickup signals use odd pins
1–15, the two AFE microphone inputs use pins 14 and 16, pin 20 carries the
static GPIO4 preamp-power command, and the remaining nine pins are ground
returns. ALT1–6 enter directly on the main/HAT section instead
of making a round trip across the break. Folding the AFE out of plane makes
pad `N` land directly on pad `N`; no in-plane rotation or crossed wiring is
required.

The placement is intentionally signal-local rather than uniformly packed.
Each raw pickup input runs through an ordered J8 -> ESD -> series resistor ->
AC-coupling lane before reaching its TL074 input.  Feedback, bias, bypass,
codec RF/reference, clock-source series, power-regulator, headphone, and line
output parts are clustered at the device pins they serve.  The four codecs
form a 2x2 bank beside the AFE boundary, while the oscillator and all four
MCLK source resistors remain in the digital region well away from the pickup
lanes.  `F.Cu` is reserved primarily for the continuous ground plane.
Passive-free vertical lanes flank the fold and divide the codec columns; a
horizontal lane between codec rows continues through the slot between the
EEPROM and footswitch header to the Pi, forming a dedicated BCLK/LRCK/I2S
trunk.  A second passive-free vertical branch beside codecs 2/4 carries MCLK
and joins both codec rows to that trunk.  The
lower codec row is raised clear of the two bottom-edge headers so their fanout
does not have to cross codec input networks.  Fitted bodies retain 0.8 mm
packing clearance; bare copper test/fiducial pads alone use a 0.5 mm allowance.

Two CH32V003F4P6 controllers are rotated directly beneath the corresponding
eight-channel halves of the 2x10 control header.  Each uses its eight 10-bit
ADC channels but returns an ADS7830-compatible 8-bit result at 0x48 or 0x49,
preserving the Pi application's existing access pattern.  This reduces the
combined straight-line wiper fanout and keeps the analog control traces out of
the clock trunk.  Four adjacent pogo pads provide shared 3.3 V/GND and separate
SWIO programming access. Their local bypass parts remain at the controller
pins; the analog LDO stays beside the Pi power entry outside the Pi keepout.

Both controllers must be flashed after assembly with the identical image in
`firmware/control-adc-ch32v003`; a hard PC0 strap selects the address at boot.

Two DNP 2x6 headers sit on the main section's bottom edge. One accepts the six
alternate line inputs at the codecs; the other exposes six 10 uF AC-coupled,
100-ohm-isolated LOUT2/ROUT2 signals from codecs 2–4, each beside a ground pin
and intended for line inputs of 10 kOhm or higher.
Those outputs are usable through the codecs' analog mixers; codecs 2–4 still
have grounded DAC data inputs and therefore are not six independent Pi
playback channels.

Ten M2.5 holes provide two Pi-aligned mounts and four hinge-reflected standoff
pairs.  The AFE columns 28 mm from the left edge and 12 mm left of the break
fold onto main-board columns 57 mm and 12 mm right of the break.  Every column
uses the Pi mounting pattern's 58 mm vertical spacing.

The break is a straight perforated line.  Its 0.6 mm NPTH holes sit halfway
between the 1x20 pin positions; twenty sacrificial copper bridges cross at the
pin centres, alternating between `B.Cu` and `F.Cu`.  Score/snap the board and
then cut and inspect every bridge before fitting the fold connectors.

Pickup-RJ45 pin 8 is no longer a second permanent ground.  A remote pickup
unit must bridge pins 1 and 8 to enable the AFE battery PFET.  A 100 kOhm
pull-up defaults the 9 V rail off when the complete RJ45 cable is unplugged;
a 10 kOhm series resistor protects the exposed MOSFET gate connection.  In
parallel, Raspberry Pi GPIO4 (physical pin 7) drives an MMBT3904 through a
10 kOhm base resistor.  Driving GPIO4 high therefore enables the same PFET
when the pickup cable is absent; low or high-impedance leaves it off unless
the cable bridge is present.  A 100 kOhm base pull-down provides fail-off
behaviour throughout Pi reset and boot.  The transistor isolates the 3.3 V
GPIO from the 9 V PFET gate, and the cable bridge remains a hardware fallback
that software cannot force off.

The complete Raspberry Pi 5 and Active Cooler projections, plus the existing
34.00 x 27.81 mm RJ45 daughterboard offset, are documented on `Dwgs.User` and
`Cmts.User`.  These drawings are mechanical references, not permission to put
bottom-side parts inside the Pi overlap strip.

Run the deterministic flow from the repository root:

```sh
python3 tools/generate_long_2l_source.py
pcb build --locked boards/LONG_2L
pcb layout --no-open --locked boards/LONG_2L/LONG_2L.zen
python3 tools/place_long_2l.py --reset-routing
python3 tools/preroute_long_2l_ground.py
python3 tools/prepare_long_2l_route.py
```

After routing/import, run `python3 tools/finish_long_2l.py` and
`python3 tools/validate_long_2l.py`.  The manufacturing exporter refuses to
emit a release unless validation passes.  Create the complete JLCPCB package
with `python3 tools/export_long_2l_manufacturing.py`.
