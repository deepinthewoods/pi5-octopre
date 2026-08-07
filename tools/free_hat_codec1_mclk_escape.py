#!/usr/bin/env python3
"""Open U1.1's outward MCLK escape through the old digital-power elbow."""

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


targets = (
    {(119.6000, 69.4300), (119.6000, 69.9242)},
    {(118.6987, 69.9916), (119.5326, 69.9916)},
    {(119.5326, 69.9916), (119.6000, 69.9242)},
)
board = pcbnew.LoadBoard(str(BOARD_PATH))
removed = 0
for track in list(board.GetTracks()):
    if isinstance(track, pcbnew.PCB_VIA):
        continue
    if (track.GetNetname() == "CODEC_3V3_D"
            and track.GetLayer() == pcbnew.F_Cu
            and {mm(track.GetStart()), mm(track.GetEnd())} in targets):
        board.Remove(track)
        removed += 1

if removed not in {1, 3}:
    raise RuntimeError(f"expected one or three digital-power tracks, removed {removed}")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Opened U1.1 MCLK escape; CODEC_3V3_D elbow awaits rerouting")
