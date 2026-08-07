#!/usr/bin/env python3
"""Checkpoint the cost HAT and clear wiper copper for signal-first routing."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
CHECKPOINT_PATH = (
    ROOT / "boards" / "HAT_4L" / "layout"
    / "layout_pre_wiper_redesign.kicad_pcb"
)

board = pcbnew.LoadBoard(str(BOARD_PATH))
pcbnew.SaveBoard(str(CHECKPOINT_PATH), board)

removed = 0
for item in list(board.GetTracks()):
    if item.GetNetname().startswith("CTRL_WIPER_"):
        board.Delete(item)
        removed += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Removed {removed} wiper track/via items after saving {CHECKPOINT_PATH.name}")
