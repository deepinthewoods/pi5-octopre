#!/usr/bin/env python3
"""Restore U1 digital power and take MCLK through the QFN corner."""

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
    ("MCLK_CODEC1", pcbnew.F_Cu,
     frozenset(((119.1500, 69.4300), (119.1500, 70.6500)))),
    ("MCLK_CODEC1", pcbnew.F_Cu,
     frozenset(((119.1500, 70.6500), (119.0500, 70.7500)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu,
     frozenset(((119.0500, 70.7500), (119.7500, 70.0500)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu,
     frozenset(((119.7500, 70.0500), (119.7500, 69.7500)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu,
     frozenset(((119.7500, 69.7500), (119.8000, 69.7000)))),
    ("MCLK_CODEC1", pcbnew.In2_Cu,
     frozenset(((119.8000, 69.7000), (119.8000, 59.9000)))),
    ("CODEC_3V3_A", pcbnew.B_Cu,
     frozenset(((113.1961, 69.1289), (118.4789, 69.1289)))),
    ("CODEC_3V3_A", pcbnew.B_Cu,
     frozenset(((118.4789, 69.1289), (119.8500, 70.5000)))),
}
to_remove = []
found = set()
for item in board.GetTracks():
    if isinstance(item, pcbnew.PCB_VIA):
        if (item.GetNetname() == "MCLK_CODEC1"
                and mm(item.GetPosition()) == (119.0500, 70.7500)):
            to_remove.append(item)
        continue
    signature = (item.GetNetname(), item.GetLayer(),
                 frozenset((mm(item.GetStart()), mm(item.GetEnd()))))
    if signature in remove_segments:
        found.add(signature)
        to_remove.append(item)
if found != remove_segments:
    raise RuntimeError(f"missing MCLK escape segments: {remove_segments - found}")
for item in to_remove:
    board.Remove(item)

def add_track(net_name, layer, first, second):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(layer)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(board.FindNet(net_name))
    board.Add(track)

# Restore the compact digital-power elbow that was removed before MCLK was
# given its final QFN-corner escape.
add_track("CODEC_3V3_D", pcbnew.F_Cu,
          (119.6000, 69.4300), (119.6000, 69.9242))
add_track("CODEC_3V3_D", pcbnew.F_Cu,
          (119.6000, 69.9242), (119.5326, 69.9916))
add_track("CODEC_3V3_D", pcbnew.F_Cu,
          (119.5326, 69.9916), (118.6987, 69.9916))

# Escape MCLK diagonally between U1.1 and U1.28, above the power elbow.
add_track("MCLK_CODEC1", pcbnew.F_Cu,
          (119.1500, 69.4300), (118.4500, 69.3000))
via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(118.4500, 69.3000))
via.SetWidth(pcbnew.FromMM(0.35))
via.SetDrill(pcbnew.FromMM(0.15))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(board.FindNet("MCLK_CODEC1"))
board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Restored U1 power, moved MCLK to the corner, and opened analog supply")
