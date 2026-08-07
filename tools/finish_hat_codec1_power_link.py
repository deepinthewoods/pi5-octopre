#!/usr/bin/env python3
"""Join the two U1 digital-power vias around the B.Cu analog-trace end."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_cost_rules.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
net = board.FindNet("CODEC_3V3_D")
points = (
    (119.6000, 69.4300),
    (119.6000, 68.6500),
    (118.1000, 68.6500),
    (118.1000, 68.8500),
    (118.6987, 69.9916),
)
for first, second in zip(points, points[1:]):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(pcbnew.B_Cu)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(net)
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Joined U1 CODEC_3V3_D groups with a B.Cu endpoint dogleg")
