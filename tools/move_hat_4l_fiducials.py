#!/usr/bin/env python3
"""Move the paired HAT fiducials into their reserved routing keepout."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
for reference in ("FID1", "FID3"):
    board.FindFootprintByReference(reference).SetPosition(
        pcbnew.VECTOR2I_MM(150.0, 57.5)
    )
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved paired HAT fiducials to 150.0, 57.5 mm")
