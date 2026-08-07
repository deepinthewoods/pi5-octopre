# R4 cost HAT — 4 layers

This is the cost-reduced companion to the premium six-layer `boards/HAT`
design. It preserves the R4 circuit, official Raspberry Pi HAT mechanics, and
external connector placement while reserving the compact controller bus before
bulk routing.

Stack:

- L1 `F.Cu`: components and primary signal/power routing
- L2 `In1.Cu`: near-continuous GND reference plane, with a grouped low-speed
  control crossing and one 2.31 mm LRCK bypass
- L3 `In2.Cu`: secondary signal routing with ground-rich fill
- L4 `B.Cu`: bottom components, signal routing, and GND fill

In1 is kept as ground everywhere except the grouped `CTRL_WIPER_13` through
`CTRL_WIPER_16` crossing and the short local LRCK bypass at codec 4. The wiper
lines are quasi-static control voltages, and grouping them confines the plane
clearance channel; clocks, data, audio, and power otherwise retain continuous
reference copper. Audio clocks and sensitive codec escapes are reserved before
the remaining nets, and the low-speed controller bus is pre-routed so
fine-pitch filter/ADC pads cannot be fenced in by bulk routing. All
cost-edition transition vias use ordinary mechanically drilled processes;
blind or buried microvias are not part of the intended build.

The checked layout is `layout/layout.kicad_pcb`; regenerate it using
`place_hat_4l.py`, `preroute_hat_4l.py`, `prepare_hat_4l_route.py`, Freerouting,
the session importer, and `finish_hat_4l.py` in that order.
