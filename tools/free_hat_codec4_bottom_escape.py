#!/usr/bin/env python3
"""Open U4.5's outward escape by removing the ground bridge below it."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"


def mm(point):
    return (round(pcbnew.ToMM(point.x), 4), round(pcbnew.ToMM(point.y), 4))


board = pcbnew.LoadBoard(str(BOARD_PATH))
removed = 0
for track in list(board.GetTracks()):
    if isinstance(track, pcbnew.PCB_VIA):
        continue
    endpoints = {mm(track.GetStart()), mm(track.GetEnd())}
    if (track.GetNetname() == "GND"
            and track.GetLayer() == pcbnew.F_Cu
            and endpoints == {(137.0000, 84.9242), (137.9000, 84.9242)}):
        board.Remove(track)
        removed += 1

if removed != 1:
    raise RuntimeError(f"expected one U4 ground bridge, removed {removed}")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Removed the GND bridge across U4.5's outward escape")
