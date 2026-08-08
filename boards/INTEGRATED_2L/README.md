# R4 integrated AFE + HAT — 2 layers, 1590XX

This prototype combines the verified R4 AFE and HAT circuits on one PCB. The
two 2x10 inter-board stack connectors are replaced by direct copper; all
functional components and external interfaces are retained. All normal
components are mounted on `F.Cu`. The sole underside component is the Pi mating
socket: a Samtec `SSM-120-L-DV-LC-M-TR` 2x20 SMD female header (`C5820990`),
mounted on `B.Cu` so it faces the Raspberry Pi below. Its 7.37 mm body preserves
useful board separation without 40 routing-blocking plated through holes. The
Pi hangs below the carrier on this socket and four mounting points, so its
projected board area is available for top-side components. Only the socket,
mounting hardware,
connector-access corridors, and enclosure bosses are treated as mechanical
keepouts.

`C5820990` is listed by LCSC but is not a verified standard JLCPCB assembly-
library item. Order it through JLCPCB global sourcing or supply/fit it
separately. The footprint follows Samtec's revision-D recommended `-DV/-LC`
land pattern: 1.02 mm SMD lands, 2.54 mm pitch, and two 1.19 mm NPTH locking-
clip holes.

Mechanical target: Hammond 1590XX. The board follows the enclosure's roughly
126 x 102 mm maximum PCB envelope and clears all four rounded lid-screw bosses.
The Pi USB-C connector is at the south wall; its USB/Ethernet connector bank is
at the east wall with extra clearance from the southeast boss.

This is intentionally a two-layer prototype. Sensitive pickup and microphone
components remain grouped in the west analogue region, while the codecs,
clocks, and control circuitry are distributed across the east side and the
reclaimed area above the underside-mounted Pi. Both layers use broad stitched
ground pours, but this layout cannot match the shielding or return-path
continuity of the premium six-layer/four-layer stack. Measure noise, crosstalk,
clock feed-through, RF immunity, and enclosure grounding before production.
