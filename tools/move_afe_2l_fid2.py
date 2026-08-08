#!/usr/bin/env python3
"""Move FID2 to the clear upper assembly rail after signal routing."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
board.FindFootprintByReference("FID2").SetPosition(
    pcbnew.VECTOR2I_MM(145.0, 47.0)
)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved AFE FID2 to 145.0, 47.0 mm")
