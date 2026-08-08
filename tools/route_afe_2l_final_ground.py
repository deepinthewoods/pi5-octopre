#!/usr/bin/env python3
"""Connect the two isolated front-side codec bypass grounds to rear ground."""

from pathlib import Path

import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))

router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
router.TRACK_WIDTH = 0.16
router.TRACK_CLEARANCE_MARGIN = 0.22
router.VIA_DIAMETER = 0.50
router.VIA_DRILL = 0.25
router.VIA_CLEARANCE_MARGIN = 0.40

for front_ref, goal in (
    ("C6", (120.80, 67.50, pcbnew.B_Cu)),
    ("C5", (135.75, 73.00, pcbnew.F_Cu)),
):
    front = next(p for p in board.FindFootprintByReference(front_ref).Pads()
                 if p.GetNetname() == "GND")
    a = front.GetPosition()
    router.route(
        board,
        "GND",
        (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y), pcbnew.F_Cu),
        goal,
        pad=4.0,
        step=0.025,
    )

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Connected C5/C6 front ground islands to the rear ground plane")
