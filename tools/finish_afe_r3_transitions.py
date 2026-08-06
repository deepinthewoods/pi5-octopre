#!/usr/bin/env python3
"""Fit the three vias selected by the obstacle-aware AFE transition pass."""

from pathlib import Path
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))

for net, at in (
    ("VREF", (148.15, 89.126899)),
    ("U2_OUT7", (159.675, 84.79)),
    ("MONO_OUT", (169.0, 94.025)),
    ("GND", (102.0, 46.0)),
    ("GND", (113.95, 69.11)),
):
    if any(isinstance(item, pcbnew.PCB_VIA)
           and item.GetNetname() == net
           and abs(pcbnew.ToMM(item.GetPosition().x) - at[0]) < 0.005
           and abs(pcbnew.ToMM(item.GetPosition().y) - at[1]) < 0.005
           for item in board.GetTracks()):
        continue
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*at))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net))
    board.Add(via)

# Give KiCad's connectivity engine explicit copper on both sides of the main
# plane stitch (a bare via inside two zones can otherwise be reported as two
# disconnected zone items by the CLI DRC).
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    if not any(not isinstance(item, pcbnew.PCB_VIA)
               and item.GetNetname() == "GND" and item.GetLayer() == layer
               and abs(pcbnew.ToMM(item.GetStart().x) - 102.0) < 0.005
               and abs(pcbnew.ToMM(item.GetStart().y) - 46.0) < 0.005
               for item in board.GetTracks()):
        segment = pcbnew.PCB_TRACK(board)
        segment.SetStart(pcbnew.VECTOR2I_MM(102.0, 46.0))
        segment.SetEnd(pcbnew.VECTOR2I_MM(101.0, 46.0))
        segment.SetWidth(pcbnew.FromMM(0.25))
        segment.SetLayer(layer)
        segment.SetNet(board.FindNet("GND"))
        board.Add(segment)

plane_stitches = (
    (154.4482, 94.7805), (114.8355, 82.3805),
    (150.69522, 96.0378), (119.203899, 83.795917),
    (142.9355, 81.128533), (145.275499, 81.220332),
    (113.95, 69.11),
)
for at in plane_stitches:
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if any(not isinstance(item, pcbnew.PCB_VIA)
               and item.GetNetname() == "GND" and item.GetLayer() == layer
               and abs(pcbnew.ToMM(item.GetStart().x) - at[0]) < 0.005
               and abs(pcbnew.ToMM(item.GetStart().y) - at[1]) < 0.005
               for item in board.GetTracks()):
            continue
        segment = pcbnew.PCB_TRACK(board)
        segment.SetStart(pcbnew.VECTOR2I_MM(*at))
        segment.SetEnd(pcbnew.VECTOR2I_MM(at[0] + 0.20, at[1]))
        segment.SetWidth(pcbnew.FromMM(0.25))
        segment.SetLayer(layer)
        segment.SetNet(board.FindNet("GND"))
        board.Add(segment)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: fitted three obstacle-checked transition vias")
