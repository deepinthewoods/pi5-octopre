#!/usr/bin/env python3
"""Move one generated GND stitch path clear of two audio-route features."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))

old_via = pcbnew.VECTOR2I_MM(126.6, 73.265265)
new_via = pcbnew.VECTOR2I_MM(126.6, 72.8)
old_corner = pcbnew.VECTOR2I_MM(124.5, 73.265265)
new_corner = pcbnew.VECTOR2I_MM(124.55, 73.7)

changed = 0
for item in board.GetTracks():
    if item.GetNetname() != "GND":
        continue
    if isinstance(item, pcbnew.PCB_VIA) and item.GetPosition() == old_via:
        item.SetPosition(new_via)
        changed += 1
        continue
    start, end = item.GetStart(), item.GetEnd()
    if start == old_via:
        item.SetStart(new_via)
        changed += 1
    if end == old_via:
        item.SetEnd(new_via)
        changed += 1
    if start == old_corner:
        item.SetStart(new_corner)
        changed += 1
    if end == old_corner:
        item.SetEnd(new_corner)
        changed += 1

if changed != 5:
    raise RuntimeError(f"expected five GND geometry edits, made {changed}")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"Adjusted {changed} GND stitch endpoints")
