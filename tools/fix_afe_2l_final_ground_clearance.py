#!/usr/bin/env python3
"""Nudge the final C6 ground transition clear of the adjacent 9 V feed."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
old = pcbnew.VECTOR2I_MM(121.225, 70.000)
new = pcbnew.VECTOR2I_MM(121.225, 70.050)
changed = 0
for item in board.GetTracks():
    if item.GetNetname() != "GND":
        continue
    if isinstance(item, pcbnew.PCB_VIA) and item.GetPosition() == old:
        item.SetPosition(new)
        changed += 1
        continue
    if item.GetStart() == old:
        item.SetStart(new)
        changed += 1
    if item.GetEnd() == old:
        item.SetEnd(new)
        changed += 1
if changed != 3:
    raise RuntimeError(f"expected three geometry edits, made {changed}")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved the C6 GND transition 0.05 mm away from AFE_9V")
