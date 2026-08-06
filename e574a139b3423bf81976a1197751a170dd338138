#!/usr/bin/env python3
"""Bridge the three top-pour islands centred on through-hole GND pads."""

from pathlib import Path
import pcbnew
import route_hat_remaining as router

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

for start, goal in (
    ((155.54, 78.78, pcbnew.F_Cu), (155.50, 77.25, pcbnew.F_Cu)),
    ((155.54, 61.00, pcbnew.F_Cu), (155.50, 63.00, pcbnew.F_Cu)),
    ((103.00, 85.16, pcbnew.F_Cu), (101.50, 85.75, pcbnew.F_Cu)),
):
    router.route(board, "GND", start, goal, pad=5.0, step=0.05)
    pcbnew.SaveBoard(str(PATH), board)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: bridged top GND PTH islands")
