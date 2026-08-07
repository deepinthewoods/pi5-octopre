#!/usr/bin/env python3
"""Return to the clean post-MCLK checkpoint after a rejected pad-via trial."""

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
remove_segments = {
    ("CODEC_3V3_D", pcbnew.In2_Cu, frozenset(((119.6000, 69.4300), (119.1150, 69.5753)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu, frozenset(((119.8000, 59.9000), (119.8000, 68.8000)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu, frozenset(((119.8000, 68.8000), (120.0500, 69.0500)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu, frozenset(((120.0500, 69.0500), (120.0500, 69.6500)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu, frozenset(((120.0500, 69.6500), (119.7500, 69.7500)))),
    ("PI_GPIO6", pcbnew.In2_Cu, frozenset(((119.4012, 57.9639), (119.4012, 68.7000)))),
    ("PI_GPIO6", pcbnew.In2_Cu, frozenset(((119.4012, 68.7000), (119.0000, 69.1012)))),
    ("PI_GPIO6", pcbnew.In2_Cu, frozenset(((119.0000, 69.1012), (119.0000, 70.0000)))),
    ("PI_GPIO6", pcbnew.In2_Cu, frozenset(((119.0000, 70.0000), (118.0054, 71.2671)))),
}
to_remove = []
for item in board.GetTracks():
    if isinstance(item, pcbnew.PCB_VIA):
        if (item.GetNetname() == "CODEC_3V3_D"
                and mm(item.GetPosition()) == (119.6000, 69.4300)):
            to_remove.append(item)
        continue
    signature = (
        item.GetNetname(), item.GetLayer(),
        frozenset((mm(item.GetStart()), mm(item.GetEnd()))),
    )
    if signature in remove_segments:
        to_remove.append(item)
for item in to_remove:
    board.Remove(item)

def add(net_name, first, second):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(pcbnew.In2_Cu)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(board.FindNet(net_name))
    board.Add(track)

add("MCLK_CODEC1", (119.8000, 59.9000), (119.8000, 69.7000))
add("MCLK_CODEC1", (119.7500, 69.7500), (119.8000, 69.7000))
add("PI_GPIO6", (119.4012, 57.9639), (119.4012, 69.8713))
add("PI_GPIO6", (119.4012, 69.8713), (118.0054, 71.2671))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print(f"Removed {len(to_remove)} rejected items and restored four trunk segments")
