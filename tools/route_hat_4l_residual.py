#!/usr/bin/env python3
"""Close named residual HAT connections against the fixed bulk route."""

from pathlib import Path
import sys

import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"

F, I2, B = pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
ROUTES = {
    "CODEC_3V3_A": [
        ((136.55, 84.43, F), (136.05, 85.50, B)),
        ((137.825, 86.90, F), (136.05, 85.50, B)),
        ((137.45, 65.57, F), (137.90, 65.57, F)),
        ((142.6858, 84.8892, F), (138.8451, 84.5951, B)),
    ],
    "CODEC_3V3_D": [
        ((132.35, 85.50, B), (125.825, 89.00, F)),
        ((135.325, 89.00, F), (136.10, 85.325, F)),
        ((136.10, 85.325, F), (132.35, 85.50, B)),
        ((140.325, 89.00, F), (135.325, 89.00, F)),
    ],
    "PI_5V": [((110.91, 46.23, F), (108.37, 46.23, F))],
    "CODEC4.CODEC4_VREF": [((138.93, 82.95, F), (140.50, 83.45, F))],
    "CODEC2.CODEC2_VMID": [
        ((136.05, 64.50, B), (136.10, 65.57, F)),
        ((136.9555, 63.5945, B), (136.9555, 63.1021, F)),
    ],
    "CODEC4.CODEC4_VMID": [
        ((136.05, 79.50, B), (136.10, 80.57, F)),
        ((137.825, 78.30, F), (136.05, 79.50, B)),
    ],
    "ADC_SD0_CODEC": [((122.43, 68.85, F), (127.00, 71.825, B))],
    "BCLK": [
        ((137.45, 85.30, F), (140.75, 85.75, F)),
        ((140.75, 85.75, I2), (131.7725, 77.2737, I2)),
    ],
    "LRCK": [((138.35, 85.30, F), (134.0863, 84.2573, I2))],
    "CODEC3_ROUT2": [((124.63, 81.15, F), (147.55, 93.20, B))],
    "CODEC4.CODEC4_RIN2_AC": [
        ((149.95, 78.78, F), (141.475, 83.30, B)),
    ],
    "ADC_SD3_CODEC": [((138.93, 83.85, F), (145.00, 84.325, F))],
    "CODEC4_I2C_SDA": [((138.675, 89.00, F), (135.07, 83.40, F))],
    "CODEC4_ROUT2": [((138.93, 81.15, F), (147.55, 98.00, B))],
    "CTRL_ADC_SWIO": [((149.375, 81.1375, F), (157.00, 80.00, B))],
    "CONTROL_3V3": [
        ((150.00, 88.675, F), (153.275, 86.8625, F)),
        ((150.00, 88.675, F), (145.945, 91.525, B)),
        ((151.00, 80.00, B), (155.225, 82.50, F)),
        ((153.275, 86.8625, F), (155.225, 82.50, F)),
        ((161.5117, 68.0234, F), (163.04, 66.00, F)),
    ],
}

if len(sys.argv) not in (2, 3) or sys.argv[1] not in ROUTES:
    raise SystemExit("usage: route_hat_4l_residual.py NET [BRANCH_INDEX]")
net = sys.argv[1]
selected_routes = ROUTES[net]
branch_index = None
if len(sys.argv) == 3:
    branch_index = int(sys.argv[2])
    selected_routes = [selected_routes[branch_index]]
board = pcbnew.LoadBoard(str(PATH))
router.LAYERS = (F, I2, B)
router.TRACK_WIDTH = 0.30 if net in {"PI_5V", "CONTROL_3V3"} else (
    0.20 if net.startswith("CODEC") else 0.16
)
router.TRACK_CLEARANCE_MARGIN = (
    0.22 if net in {"CODEC4.CODEC4_VMID", "CODEC4.CODEC4_RIN2_AC"}
    else 0.24 if net in {"BCLK", "LRCK", "ADC_SD0_CODEC",
                         "CODEC3_ROUT2", "CODEC4_ROUT2"}
    else 0.30
)
router.VIA_DIAMETER = 0.50
router.VIA_DRILL = 0.30
router.VIA_CLEARANCE_MARGIN = 0.35
if net in {"BCLK", "LRCK"}:
    x = 137.45 if net == "BCLK" else 138.35
    escape = pcbnew.PCB_TRACK(board)
    escape.SetStart(pcbnew.VECTOR2I_MM(x, 84.43))
    escape.SetEnd(pcbnew.VECTOR2I_MM(x, 85.30))
    escape.SetWidth(pcbnew.FromMM(0.16))
    escape.SetLayer(F)
    escape.SetNet(board.FindNet(net))
    board.Add(escape)
if net == "BCLK":
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(140.75, 85.75))
    via.SetWidth(pcbnew.FromMM(0.50))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(F, B)
    via.SetNet(board.FindNet(net))
    board.Add(via)
if net == "CONTROL_3V3" and branch_index == 3:
    selected_routes = [((153.50, 89.00, I2), (155.225, 82.50, F))]
    for start, end in (
        ((153.275, 86.8625), (153.275, 88.30)),
        ((153.275, 88.30), (153.50, 89.00)),
    ):
        escape = pcbnew.PCB_TRACK(board)
        escape.SetStart(pcbnew.VECTOR2I_MM(*start))
        escape.SetEnd(pcbnew.VECTOR2I_MM(*end))
        escape.SetWidth(pcbnew.FromMM(0.30))
        escape.SetLayer(F)
        escape.SetNet(board.FindNet(net))
        board.Add(escape)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(153.50, 89.00))
    via.SetWidth(pcbnew.FromMM(0.50))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(F, B)
    via.SetNet(board.FindNet(net))
    board.Add(via)
for start, goal in selected_routes:
    router.route(board, net, start, goal, pad=8.0, step=0.025)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"Closed {len(selected_routes)} residual branch(es) for {net}")
