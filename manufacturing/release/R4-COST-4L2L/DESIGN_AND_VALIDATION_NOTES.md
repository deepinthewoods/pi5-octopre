# R4 editions and manufacturing choice

R4 is maintained as two electrically compatible PCB-stack editions. Do not
mix fabrication files between them.

| Edition | HAT | AFE | Intended use |
| --- | --- | --- | --- |
| Premium `R4-6L4L` | 6 layers | 4 layers | Best reference-plane continuity, noise margin, and EMI robustness |
| Cost `R4-COST-4L2L` | 4 layers | 2 layers | Lower bare-PCB cost with the same circuit and connector placement |

The preserved premium release is in `manufacturing/release/R4` and
`manufacturing/pi-hat-8x2-R4-6L4L-premium-complete.zip`.

The cost HAT retains a near-continuous In1 GND plane. A grouped channel carries
the four quasi-static `CTRL_WIPER_13` through `CTRL_WIPER_16` nets, and a
2.31 mm local LRCK bypass clears the codec-4 ground escape. Its In2 layer is
used for secondary signals and ground-rich fill. The cost AFE relies on broad,
stitched GND pours on both outer layers and therefore cannot provide the same
continuous shielding as its four-layer counterpart.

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
