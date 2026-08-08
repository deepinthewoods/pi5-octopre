# R4 cost AFE — 2 layers

This is the cost-reduced companion to the premium `boards/AFE` design. It
keeps the R4 analog front end, including the wider microphone-socket spacing
and the aligned MIC/PIP/GND breakout headers. Alternate line inputs 1-6 now
live on the HAT and are no longer routed through this board.

Stack:

- L1 `F.Cu`: components, short sensitive/audio routes, and stitched GND fill
- L2 `B.Cu`: secondary routing and broad stitched GND return fill

The board intentionally has no internal shield/reference plane. Keep clocked
or high-current wiring away from the microphone end, fit every specified GND
stitch via, and validate input-referred noise and RF immunity on a prototype
before committing to production. Use the premium four-layer AFE where the
lowest noise floor or highest EMI margin is more important than PCB cost.

The HAT link is a bottom-side 2x7 socket carrying eight buffered pickup
channels, the two microphone channels, three interspersed grounds, and the
GPIO4 preamp-power enable. It mates straight through with the HAT's top-side
2x7 male header.

The production candidate is `layout/layout.kicad_pcb`; it is fully routed and
passed KiCad DRC with zero violations and zero unconnected items. The final
THT-header checkpoint is `layout/routed_final_tht_2026-08-08.kicad_pcb`.
Placement regeneration tools are development aids and must not overwrite the
routed release candidate.

## SMT-header variant

This sibling uses JLCPCB-assembled SMT headers. The original THT project remains in the non-`_SMT` directory. Tented vias at the former THT pad centres preserve the verified net mapping.
