#!/usr/bin/env python3
"""Join the new MCLK corner via to its original clear In2 trunk."""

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
targets = {
    ("PI_GPIO6", frozenset(((119.4012, 57.9639), (119.4012, 69.8713)))),
    ("PI_GPIO6", frozenset(((119.4012, 69.8713), (118.0054, 71.2671)))),
    ("CODEC_3V3_D", frozenset(((119.1150, 59.8283), (119.1150, 69.5753)))),
    ("CODEC_3V3_D", frozenset(((119.1150, 69.5753), (118.6987, 69.9916)))),
    ("PI_GPIO13", frozenset(((118.4766, 71.8497), (120.0416, 70.2847)))),
}
found = set()
to_remove = []
for item in board.GetTracks():
    if isinstance(item, pcbnew.PCB_VIA) or item.GetLayer() != pcbnew.In2_Cu:
        continue
    signature = (item.GetNetname(),
                 frozenset((mm(item.GetStart()), mm(item.GetEnd()))))
    if signature in targets:
        found.add(signature)
        to_remove.append(item)
if found != targets:
    raise RuntimeError(f"missing local inner trunks: {targets - found}")
for item in to_remove:
    board.Remove(item)

net = board.FindNet("MCLK_CODEC1")
points = (
    (118.4500, 69.3000),
    (117.9000, 69.8500),
    (117.9000, 70.5000),
    (119.8000, 70.5000),
    (119.8000, 59.9000),
)
for first, second in zip(points, points[1:]):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(pcbnew.In2_Cu)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(net)
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Joined MCLK to its original trunk and opened GPIO6/digital power")
