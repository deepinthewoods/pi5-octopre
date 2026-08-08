#!/usr/bin/env python3
"""Nudge the wiper-13 transition clear of the adjacent header drill."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
old = pcbnew.VECTOR2I_MM(159.62, 83.93)
new = pcbnew.VECTOR2I_MM(159.55, 83.93)
changed = 0
for item in board.GetTracks():
    if item.GetNetname() != "CTRL_WIPER_13":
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
if changed < 2:
    raise RuntimeError(f"expected a via and connected tracks, changed {changed}")
pcbnew.SaveBoard(str(PATH), board)
print(f"Adjusted {changed} wiper-13 via/track endpoints")
