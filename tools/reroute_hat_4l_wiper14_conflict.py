#!/usr/bin/env python3
"""Move the wiper-14 cross-board run to In2, freeing the MCU power escape."""

from pathlib import Path

import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "CTRL_WIPER_14"
            and item.GetLayer() == pcbnew.F_Cu):
        start, end = item.GetStart(), item.GetEnd()
        points = ((pcbnew.ToMM(start.x), pcbnew.ToMM(start.y)),
                  (pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)))
        if all(141.9 <= x <= 156.9 and 87.0 <= y <= 88.1
               for x, y in points):
            board.Delete(item)

router.LAYERS = (pcbnew.In2_Cu, pcbnew.B_Cu)
router.TRACK_WIDTH = 0.12
router.TRACK_CLEARANCE_MARGIN = 0.20
router.VIA_DIAMETER = 0.50
router.VIA_DRILL = 0.30
router.VIA_CLEARANCE_MARGIN = 0.35
router.route(
    board, "CTRL_WIPER_14",
    (142.0, 87.93, pcbnew.In2_Cu),
    (156.85, 87.18, pcbnew.In2_Cu),
    pad=5.0, step=0.025,
)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved the wiper-14 cross-board run from F.Cu to In2.Cu")
