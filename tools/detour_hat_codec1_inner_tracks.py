#!/usr/bin/env python3
"""Detour two In2 trunks around the new U1.2 digital-power via."""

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


def add_path(board, net_name, points):
    net = board.FindNet(net_name)
    for first, second in zip(points, points[1:]):
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pcbnew.VECTOR2I_MM(*first))
        track.SetEnd(pcbnew.VECTOR2I_MM(*second))
        track.SetLayer(pcbnew.In2_Cu)
        track.SetWidth(pcbnew.FromMM(0.12))
        track.SetNet(net)
        board.Add(track)


board = pcbnew.LoadBoard(str(BOARD_PATH))

targets = {
    ("MCLK_CODEC1", frozenset(((119.8000, 59.9000), (119.8000, 69.7000)))),
    ("MCLK_CODEC1", frozenset(((119.7500, 69.7500), (119.8000, 69.7000)))),
    ("PI_GPIO6", frozenset(((119.4012, 57.9639), (119.4012, 69.8713)))),
    ("PI_GPIO6", frozenset(((119.4012, 69.8713), (118.0054, 71.2671)))),
}
found = set()
to_remove = []
for track in board.GetTracks():
    if isinstance(track, pcbnew.PCB_VIA) or track.GetLayer() != pcbnew.In2_Cu:
        continue
    signature = (
        track.GetNetname(),
        frozenset((mm(track.GetStart()), mm(track.GetEnd()))),
    )
    if signature in targets:
        found.add(signature)
        to_remove.append(track)
if found != targets:
    raise RuntimeError(f"missing inner-track targets: {targets - found}")
for track in to_remove:
    board.Remove(track)

add_path(board, "MCLK_CODEC1", (
    (119.8000, 59.9000),
    (119.8000, 68.8000),
    (120.0500, 69.0500),
    (120.0500, 69.6500),
    (119.7500, 69.7500),
))

add_path(board, "PI_GPIO6", (
    (119.4012, 57.9639),
    (119.4012, 68.7000),
    (119.0000, 69.1012),
    (119.0000, 70.0000),
    (118.0054, 71.2671),
))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Detoured MCLK_CODEC1 and PI_GPIO6 around the U1.2 power via")
