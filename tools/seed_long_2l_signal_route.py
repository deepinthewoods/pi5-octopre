#!/usr/bin/env python3
"""Seed LONG_2L from the verified pre-ground signal-routing checkpoint.

The destination is the regenerated placement with source-backed LRCK jumper,
GND dogbones, and split planes.  Copy only non-GND routed copper; the route
repair pass will remove and rebuild any net that conflicts with a newly
reserved dogbone.  Break bridges already exist in the destination.
"""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "LONG_2L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
SOURCE_PATH = LAYOUT / "all_signal_routed_checkpoint.kicad_pcb"
SKIP_NETS = {"GND", "LRCK", "LRCK_U6"}


def mm(p):
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)


def is_break_bridge(item):
    if isinstance(item, pcbnew.PCB_VIA):
        return False
    sx, sy = mm(item.GetStart())
    ex, ey = mm(item.GetEnd())
    return (abs(sx - 181.0) < 0.02 and abs(ex - 189.0) < 0.02
            or abs(ex - 181.0) < 0.02 and abs(sx - 189.0) < 0.02)


board = pcbnew.LoadBoard(str(BOARD_PATH))
source = pcbnew.LoadBoard(str(SOURCE_PATH))
if board is None or source is None:
    raise RuntimeError("failed to load destination or signal checkpoint")

non_ground_existing = [item for item in board.GetTracks()
                       if item.GetNetname() != "GND" and not is_break_bridge(item)]
if non_ground_existing:
    raise RuntimeError("destination already contains non-break signal routing")

copied_tracks = 0
copied_vias = 0
for item in source.GetTracks():
    net_name = item.GetNetname()
    if net_name in SKIP_NETS or is_break_bridge(item):
        continue
    target_net = board.FindNet(net_name)
    if target_net is None:
        raise RuntimeError(f"checkpoint net is absent from regenerated board: {net_name}")
    if isinstance(item, pcbnew.PCB_VIA):
        clone = pcbnew.PCB_VIA(board)
        clone.SetPosition(item.GetPosition())
        clone.SetWidth(item.GetWidth(pcbnew.F_Cu))
        clone.SetDrill(item.GetDrill())
        clone.SetLayerPair(item.TopLayer(), item.BottomLayer())
        clone.SetNet(target_net)
        board.Add(clone)
        copied_vias += 1
    else:
        clone = pcbnew.PCB_TRACK(board)
        clone.SetStart(item.GetStart())
        clone.SetEnd(item.GetEnd())
        clone.SetLayer(item.GetLayer())
        clone.SetWidth(item.GetWidth())
        clone.SetNet(target_net)
        board.Add(clone)
        copied_tracks += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Seeded {copied_tracks} signal tracks and {copied_vias} signal vias")
