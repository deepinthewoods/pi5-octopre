#!/usr/bin/env python3
"""Bridge one selected top-pour GND island directly to the main top plane."""

from pathlib import Path
import sys
import pcbnew
import route_hat_remaining as router

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
ROUTES = (
    ((150.69522, 96.0378, pcbnew.F_Cu), (150.75, 97.75, pcbnew.F_Cu)),
    ((154.4482, 94.7805, pcbnew.F_Cu), (153.75, 92.0, pcbnew.F_Cu)),
    ((119.203899, 83.795917, pcbnew.F_Cu), (119.25, 91.5, pcbnew.F_Cu)),
    ((142.9355, 81.128533, pcbnew.F_Cu), (143.0, 86.0, pcbnew.F_Cu)),
    ((114.8355, 82.3805, pcbnew.F_Cu), (107.25, 79.5, pcbnew.F_Cu)),
    ((113.95, 69.11, pcbnew.F_Cu), (110.75, 70.25, pcbnew.F_Cu)),
)
if len(sys.argv) != 2:
    raise SystemExit("usage: bridge_afe_top_ground_via_island.py INDEX")
index = int(sys.argv[1])
board = pcbnew.LoadBoard(str(PATH))
router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
router.route(board, "GND", *ROUTES[index], pad=12.0, step=0.05)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"AFE: bridged top GND via island {index}")
