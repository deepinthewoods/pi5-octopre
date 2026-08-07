# R4 implementation

R4 keeps the R3 audio, control, output, and mechanical architecture and revises
the AFE-facing input system.

## External inputs

- AFE J9 is one 2 x 8, 2.54 mm pickup block. Odd pins are pickup channels 1–8;
  each adjacent even pin is ground.
- AFE J2 supplies six alternate mono line inputs as signal/ground pairs.
- AFE J5/J7 are right-facing PJ-313E-8A CTIA microphone sockets (C145815).
  Sleeve is microphone plus plug-in power, ring 2 is ground, and the unused
  headphone contacts are isolated. J4/J6 retain DNP `MIC/PIP/GND` solder-hole
  breakouts for custom wiring. Plug-in power is 3.3 V through 2.2 kOhm and is
  enabled by default. Cut JP1 or JP2 to disable that channel's bias;
  solder-bridge it to restore bias.
- The two microphone sockets have 14 mm centre spacing. J4 and J6 are directly
  behind and aligned with their corresponding socket axes.
- HAT J4/J6 are PJ-313D-6A TRS headphone and line-output sockets (C95463),
  with tip left, ring right, and sleeve ground. DNP J5/J7 solder-hole breakouts
  expose `L/R/GND` for alternate customer-wired sockets.
- Two quad low-capacitance ESD arrays protect the eight alternate inputs.
- The clean eight-channel output and active mono output remain available as J3
  and J8 respectively.

## Codec selection and compatibility

The normal buffered pickups use each ES8388 `LIN1`/`RIN1` pair. The alternate
inputs use `LIN2`/`RIN2`, with 1 uF AC coupling, 1 kOhm series resistance, and a
3.3 nF C0G RF shunt on the HAT. Software selects which pair feeds each codec's
two ADC channels; R4 still captures eight channels simultaneously.

Even pins 2–16 of the 2 x 10 AFE/HAT stack carry the eight alternate inputs in
R4. They were ground in R3, so R4 AFE and HAT boards are a matched pair and must
not be mixed with earlier revisions. No positive power rail crosses the stack.

## Placement

The pickup inputs form a compact 2.54 mm block at the AFE top edge. The six line
inputs and microphone wiring holes are grouped along the remaining top edge;
the two CTIA sockets are stacked at the upper-right edge and open to the right.
The dense ESD arrays and selected service pads use the reverse side where needed
to preserve connector access and mechanical clearance.

The AFE is a four-layer board with an uninterrupted In1 ground plane. The HAT
uses six layers with uninterrupted ground on In1 and In4, placing every signal
layer adjacent to a continuous reference. Codec 1 sits nearest the output
stage, clock test points are local to their source resistors, the DAC source
resistor is beside Pi pin 40, and codec-1 headphone power has a separate
ferrite branch from the analog rail.
