# R4 integrated AFE + HAT — 2 layers, 1590XX

This prototype combines the verified R4 AFE and HAT circuits on one PCB. The
two 2x10 inter-board stack connectors are replaced by direct copper; all
functional components and external interfaces are retained. Components are
mounted on `F.Cu` only, with the Raspberry Pi 5 above the board on the original
40-pin socket and four mounting points.

Mechanical target: Hammond 1590XX. The board follows the enclosure's roughly
126 x 102 mm maximum PCB envelope and clears all four rounded lid-screw bosses.
The Pi USB-C connector is at the south wall; its USB/Ethernet connector bank is
at the east wall with extra clearance from the southeast boss.

This is intentionally a two-layer prototype. Sensitive pickup and microphone
components are kept in a quiet west/north analog region, while the Pi, clocks,
codecs, and digital control occupy the east/south region. Both layers use broad
stitched ground pours, but this layout cannot match the shielding or return-path
continuity of the premium six-layer/four-layer stack. Measure noise, crosstalk,
clock feed-through, RF immunity, and enclosure grounding before production.
