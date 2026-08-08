#!/usr/bin/env python3
"""Remove routed HAT signal copper while preserving zones and placement."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"

board = pcbnew.LoadBoard(str(BOARD))
removed = 0
for item in list(board.GetTracks()):
    if item.GetNetname() != "GND":
        board.Delete(item)
        removed += 1
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD), board)
print(f"Removed {removed} non-ground route items")
