# R4 cost HAT — 4 layers

This is the cost-reduced companion to the premium six-layer `boards/HAT`
design. It uses the official Raspberry Pi mounting pattern with a solid
bottom I/O skirt and no cooler/ribbon cutout. The active layout is a checked,
unrouted placement draft for the revised circuit.

Stack:

- L1 `F.Cu`: components and primary signal/power routing
- L2 `In1.Cu`: near-continuous GND reference plane, with a grouped low-speed
  control crossing and one 2.31 mm LRCK bypass
- L3 `In2.Cu`: secondary signal routing with ground-rich fill
- L4 `B.Cu`: bottom components, signal routing, and GND fill

The HAT now carries alternate line inputs 1-6 and codec line outputs 3-8 at
its bottom edge. The AFE link is a straight-through 2x7 header carrying eight
buffered pickup channels, two AFE microphone channels, three grounds, and the
GPIO4 preamp-power enable. Sixteen controls use one CH32V003 and two 74HC4051
analog multiplexers while retaining the two-address software interface.

Routing should keep In1 as continuous ground, use In2 for secondary signals,
and preserve the component-free MCLK/BCLK/LRCK corridor through the codec
bank. All vias are ordinary mechanically drilled through vias; blind or buried
microvias are not intended.

The checked placement is `layout/layout.kicad_pcb`; regenerate it with
`tools/place_hat_4l.py`. Do not fabricate the current board until routing is
complete and KiCad reports zero unconnected items.
