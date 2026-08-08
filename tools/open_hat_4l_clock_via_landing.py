#!/usr/bin/env python3
"""Swap C71 with TP12 to expose a standard codec-4 clock via landing."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
c71 = board.FindFootprintByReference("C71")
old_pads = [pad.GetPosition() for pad in c71.Pads()]
for item in list(board.GetTracks()):
    if item.GetStart() in old_pads or item.GetEnd() in old_pads:
        board.Delete(item)
c71.SetPosition(pcbnew.VECTOR2I_MM(144.0, 89.0))
c71.SetOrientationDegrees(90)
board.FindFootprintByReference("TP12").SetPosition(
    pcbnew.VECTOR2I_MM(143.0, 91.0)
)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved C71 to 144,89 and TP12 to 143,91")
