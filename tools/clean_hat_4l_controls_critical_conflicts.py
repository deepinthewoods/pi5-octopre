#!/usr/bin/env python3
"""Resolve the three conflicts found when critical routes follow controls."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
for item in list(board.GetTracks()):
    if item.GetNetname() == "LRCK":
        board.Delete(item)

narrow = {
    "fa666209-97ca-4930-b13a-e907dbd1b37f",
    "c47244ed-7d44-47d8-9f9b-5c914a9e68b8",
}
changed = 0
for item in board.GetTracks():
    if item.m_Uuid.AsString() in narrow:
        item.SetWidth(pcbnew.FromMM(0.16))
        changed += 1
if changed != 2:
    raise RuntimeError(f"expected two neck segments, changed {changed}")
pcbnew.SaveBoard(str(PATH), board)
print("Removed the conflicting LRCK attempt and narrowed two output necks")
