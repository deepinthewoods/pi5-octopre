# R4 cost HAT — 4 layers

This is the cost-reduced companion to the premium six-layer `boards/HAT`
design. It uses the official Raspberry Pi mounting pattern with a solid
bottom I/O skirt and no cooler/ribbon cutout. The active layout is fully
routed and passed KiCad DRC with zero violations and zero unconnected items.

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

The completed route keeps the codec clock corridor short and uses ground-rich
fill plus stitching on all four layers. Most vias are 0.50/0.30 mm; twenty
mechanically drilled through vias in the dense codec/control cleanup use
0.40/0.20 mm. These are not blind/buried microvias, but JLCPCB treats them as
a high-density capability and may apply an added fabrication charge.

The production candidate is `layout/layout.kicad_pcb`; the final THT-header
checkpoint is `layout/routed_final_tht_2026-08-08.kicad_pcb`. Placement
regeneration tools are development aids and must not overwrite the routed
release candidate.

## SMT-header variant

This sibling uses JLCPCB-assembled SMT headers. The original THT project remains in the non-`_SMT` directory. Tented vias at the former THT pad centres preserve the verified net mapping.
