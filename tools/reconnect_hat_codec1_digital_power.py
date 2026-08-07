#!/usr/bin/env python3
"""Reconnect U1 digital power after the MCLK escape was established."""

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


def mm(point):
    return (round(pcbnew.ToMM(point.x), 4), round(pcbnew.ToMM(point.y), 4))


# Three inner trunks passed directly below or beside U1.2 while it had no via.
# Cut the local segments, install the power via, and give MCLK the narrow clear
# corridor between the new and existing power vias. GPIO6 and the old power
# trunk are reconnected by the incremental router afterward.
cut_targets = {
    ("MCLK_CODEC1", frozenset(((119.8000, 59.9000), (119.8000, 69.7000)))),
    ("MCLK_CODEC1", frozenset(((119.7500, 69.7500), (119.8000, 69.7000)))),
    ("PI_GPIO6", frozenset(((119.4012, 57.9639), (119.4012, 69.8713)))),
    ("PI_GPIO6", frozenset(((119.4012, 69.8713), (118.0054, 71.2671)))),
    ("CODEC_3V3_D", frozenset(((119.1150, 59.8283), (119.1150, 69.5753)))),
    ("CODEC_3V3_D", frozenset(((119.1150, 69.5753), (118.6987, 69.9916)))),
}
found = set()
to_remove = []
for item in board.GetTracks():
    if isinstance(item, pcbnew.PCB_VIA) or item.GetLayer() != pcbnew.In2_Cu:
        continue
    signature = (
        item.GetNetname(),
        frozenset((mm(item.GetStart()), mm(item.GetEnd()))),
    )
    if signature in cut_targets:
        found.add(signature)
        to_remove.append(item)
if found != cut_targets:
    raise RuntimeError(f"missing inner segments: {cut_targets - found}")
for item in to_remove:
    board.Remove(item)

# A 0.35/0.15 mm via in the elongated U1.2 pad clears both adjacent pads and
# the newly established MCLK route. It avoids crossing the clock on F.Cu.
via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(119.6000, 69.4300))
via.SetWidth(pcbnew.FromMM(0.30))
via.SetDrill(pcbnew.FromMM(0.15))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(net)
board.Add(via)

for first, second in zip(
    ((119.8000, 59.9000), (119.8000, 68.7000),
     (119.1200, 69.3800), (119.1200, 69.8500)),
    ((119.8000, 68.7000), (119.1200, 69.3800),
     (119.1200, 69.8500), (119.7500, 69.7500)),
):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetLayer(pcbnew.In2_Cu)
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetNet(board.FindNet("MCLK_CODEC1"))
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Installed U1.2 power via, detoured MCLK, and opened GPIO6/power trunks")
