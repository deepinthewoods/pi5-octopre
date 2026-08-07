#!/usr/bin/env python3
"""Keep the W13 escape and move one F.Cu ground segment around its via."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "gap_close_rejected.kicad_pcb"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
BACKUP_PATH = LAYOUT / "layout_before_wiper13.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"


def mm(point):
    return (round(pcbnew.ToMM(point.x), 4), round(pcbnew.ToMM(point.y), 4))


board = pcbnew.LoadBoard(str(SOURCE))
shutil.copy2(BOARD_PATH, BACKUP_PATH)
target = frozenset(((136.9067, 96.5083), (138.3518, 97.9534)))
removed = 0
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "GND"
            and item.GetLayer() == pcbnew.F_Cu
            and frozenset((mm(item.GetStart()), mm(item.GetEnd()))) == target):
        board.Remove(item)
        removed += 1
if removed != 1:
    raise RuntimeError(f"expected one GND segment, removed {removed}")

gnd = board.FindNet("GND")
points = (
    (136.9067, 96.5083),
    (136.9000, 96.0000),
    (138.8000, 96.0000),
    (138.3518, 97.9534),
)
for first, second in zip(points, points[1:]):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(pcbnew.F_Cu)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(gnd)
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Accepted W13 and detoured the conflicting F.Cu ground segment")
