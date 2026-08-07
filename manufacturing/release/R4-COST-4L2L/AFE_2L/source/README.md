# R4 cost AFE — 2 layers

This is the cost-reduced companion to the premium `boards/AFE` design. It
keeps the R4 electrical design and connector placement, including the wider
microphone-socket spacing and the aligned MIC/PIP/GND breakout headers.

Stack:

- L1 `F.Cu`: components, short sensitive/audio routes, and stitched GND fill
- L2 `B.Cu`: secondary routing and broad stitched GND return fill

The board intentionally has no internal shield/reference plane. Keep clocked
or high-current wiring away from the microphone end, fit every specified GND
stitch via, and validate input-referred noise and RF immunity on a prototype
before committing to production. Use the premium four-layer AFE where the
lowest noise floor or highest EMI margin is more important than PCB cost.

The checked layout is `layout/layout.kicad_pcb`; regenerate placement and
routing with the `tools/*afe_2l*.py` scripts.
