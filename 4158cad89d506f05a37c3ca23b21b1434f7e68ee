#!/usr/bin/env python3
"""Close deterministic cross-layer stubs left by the incremental R3 router."""

from pathlib import Path
import math
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))


def point(item):
    p = item.GetPosition()
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)


def add_track(net, layer, start, end, width=0.16):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*start))
    item.SetEnd(pcbnew.VECTOR2I_MM(*end))
    item.SetWidth(pcbnew.FromMM(width))
    item.SetLayer(layer)
    item.SetNet(board.FindNet(net))
    board.Add(item)


def add_via(net, xy):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*xy))
    item.SetWidth(pcbnew.FromMM(0.60))
    item.SetDrill(pcbnew.FromMM(0.30))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(board.FindNet(net))
    board.Add(item)


tracks = list(board.GetTracks())

# Remove the one exact duplicate via emitted while two branches of the same
# MONO_BUFFERED tree converged on the same grid point.
seen = False
for item in tracks:
    if (isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "MONO_BUFFERED"
            and math.dist(point(item), (108.3, 79.725)) < 0.01):
        if seen:
            board.Remove(item)
        else:
            seen = True

# Move the long mono-output run 0.275 mm farther from mounting hole H4.
for item in tracks:
    if not isinstance(item, pcbnew.PCB_TRACK) or isinstance(item, pcbnew.PCB_VIA):
        continue
    if item.GetNetname() != "MONO_ISOLATED" or item.GetLayer() != pcbnew.B_Cu:
        continue
    a, b = item.GetStart(), item.GetEnd()
    ends = {(round(pcbnew.ToMM(a.x), 3), round(pcbnew.ToMM(a.y), 3)),
            (round(pcbnew.ToMM(b.x), 3), round(pcbnew.ToMM(b.y), 3))}
    if ends == {(161.0, 94.875), (174.4, 94.875)}:
        board.Remove(item)
        add_track("MONO_ISOLATED", pcbnew.B_Cu, (161.0, 94.875), (162.0, 94.60))
        add_track("MONO_ISOLATED", pcbnew.B_Cu, (162.0, 94.60), (173.8, 94.60))
        add_track("MONO_ISOLATED", pcbnew.B_Cu, (173.8, 94.60), (174.4, 94.875))

# Exact layer transitions and the handful of sub-grid endpoint joins reported
# by KiCad. These are all on a single net and intentionally short.
add_via("AFE_9V", (116.305, 71.475))
add_track("VREF", pcbnew.B_Cu, (148.0, 89.3269), (148.0, 89.50))
add_via("VREF", (148.0, 89.50))
add_via("U1_OUT2", (118.975, 71.10))
add_via("U1_OUT3", (125.875, 71.00))
add_track("U2_OUT7", pcbnew.B_Cu, (159.675, 84.79), (159.73, 84.89))
add_via("U2_OUT7", (159.73, 84.89))
add_track("MONO_ISOLATED", pcbnew.B_Cu, (177.0, 96.175), (177.2, 96.20))
add_via("MONO_ISOLATED", (177.2, 96.20))
add_via("MONO_OUT", (169.0, 94.225))
add_via("MONO_BUFFERED", (111.9, 84.625))
add_track("MONO_SUM_NODE", pcbnew.B_Cu, (136.625, 87.0), (136.825, 87.0))
add_via("MONO_SUM_NODE", (136.625, 87.0))
add_via("MONO_SUM_INVERTED", (114.0, 77.625))
add_track("MONO_PHASE_NODE", pcbnew.F_Cu, (108.5, 73.925), (108.3, 73.975))
add_via("MONO_PHASE_NODE", (108.3, 73.975))
add_via("MONO_PHASE_NODE", (108.5, 78.675))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: repaired R3 cross-layer stubs")
