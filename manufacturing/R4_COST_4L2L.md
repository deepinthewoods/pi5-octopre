# R4 editions and manufacturing choice

R4 is maintained as two electrically compatible PCB-stack editions. Do not
mix fabrication files between them.

| Edition | HAT | AFE | Intended use |
| --- | --- | --- | --- |
| Premium `R4-6L4L` | 6 layers | 4 layers | Best reference-plane continuity, noise margin, and EMI robustness |
| Cost `R4-COST-4L2L` | 4 layers | 2 layers | Lower bare-PCB cost and revised split-board connector placement |

The preserved premium release is in `manufacturing/release/R4` and
`manufacturing/pi-hat-8x2-R4-6L4L-premium-complete.zip`.

The current cost edition is fully routed. Both boards pass KiCad DRC with zero
violations and zero unconnected items. The HAT has a solid outline with a 5 mm
bottom I/O skirt, alternate line inputs 1-6 and codec line outputs 3-8 on the
HAT edge, and a single CH32V003 plus two 74HC4051s for the 16 controls. The AFE
and HAT mate through a straight-through 2x7 stack connector carrying eight
buffered pickups, two microphone channels, three grounds, and GPIO4
preamp-power enable.

The cost AFE uses one-sided SMT assembly. Every fitted SMD part is on `B.Cu`;
the through-hole headers are excluded from the standard JLCPCB CPL and remain
manual-fit items. `F.Cu` carries crossovers and the primary ground-rich fill,
with no fitted SMT placements.

The completed HAT uses In1 as its primary ground reference and In2 for
secondary signals with ground-rich fill. Dense ground-pad cleanup uses twenty
0.40 mm diameter / 0.20 mm drill mechanically drilled through vias; these are
within JLCPCB's multilayer capability but may invoke its high-density/extra-cost
process. The cost AFE relies on broad, stitched GND pours on both outer layers
and therefore cannot provide the same continuous shielding as its four-layer
counterpart.

The `R4-COST-4L2L-QUOTE-*` archives are pricing aids only. Their copper is
incomplete and they must not be fabricated or assembled.

Before volume manufacture of the cost edition, build at least one complete
stack and compare it with the premium edition for:

- A-weighted and unweighted input-referred noise with microphone gain enabled
- 50/60 Hz hum with all intended cables and chassis wiring connected
- codec clock/feed-through spurs during simultaneous eight-channel capture
- headphone/line-output crosstalk into high-gain microphone inputs
- RF immunity and ESD behaviour at both microphone sockets and breakout pins

Use the premium edition if the cost prototype misses the product's noise or EMC
margin. Passing PCB DRC establishes manufacturability and connectivity, not
analog performance equivalence.
