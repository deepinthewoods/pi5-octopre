#!/usr/bin/env python3
"""Jog only the tail of HP_L_WIPER between the footswitch pads on In2."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
old_x = pcbnew.FromMM(113.1225)
new_x = pcbnew.FromMM(114.35)
join_y = pcbnew.FromMM(85.5101)
dogleg_y = pcbnew.FromMM(96.6)
bottom_y = pcbnew.FromMM(99.42)
changed = 0
net_code = None
width = pcbnew.FromMM(0.16)

for item in board.GetTracks():
    if item.GetNetname() != "HP_L_WIPER":
        continue
    net_code = item.GetNetCode()
    if isinstance(item, pcbnew.PCB_VIA):
        continue
    start, end = item.GetStart(), item.GetEnd()
    if start == pcbnew.VECTOR2I(110256700, 82644300) and end == pcbnew.VECTOR2I(new_x, join_y):
        item.SetEnd(pcbnew.VECTOR2I(old_x, join_y))
        changed += 1
    elif start == pcbnew.VECTOR2I(new_x, join_y) and end == pcbnew.VECTOR2I(new_x, bottom_y):
        item.SetStart(pcbnew.VECTOR2I(old_x, join_y))
        item.SetEnd(pcbnew.VECTOR2I(old_x, dogleg_y))
        changed += 1

if changed != 2 or net_code is None:
    raise RuntimeError(f"expected 2 HP_L_WIPER track changes, made {changed}")

for start, end in (
    ((old_x, dogleg_y), (new_x, dogleg_y)),
    ((new_x, dogleg_y), (new_x, bottom_y)),
):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I(*start))
    track.SetEnd(pcbnew.VECTOR2I(*end))
    track.SetLayer(pcbnew.In2_Cu)
    track.SetWidth(width)
    track.SetNetCode(net_code)
    board.Add(track)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Jogged the HP_L_WIPER tail between J2 pins 3 and 4 on In2.Cu")
