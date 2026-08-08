#!/usr/bin/env python3
"""Add only the verified, direct AFE ground-plane stitching vias."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
gnd = board.FindNet("GND")

# Each point lies in overlapping F/B GND fills and has been checked against
# component pads and routed non-ground copper.  Deliberately omit the two
# islands which would require long trace bridges through the dense channel-4
# routing corridor; the zone fill is configured to discard those slivers.
points = (
    (130.65, 64.18),
    (110.53, 66.01),
    (131.25, 86.55),
    (131.05, 75.29),
    (113.15, 67.84),
    (164.37, 62.18),
)

for x, y in points:
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(x, y))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    board.Add(via)

for zone in board.Zones():
    if zone.GetNetname() == "GND":
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        zone.SetNeedRefill(True)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"Added {len(points)} verified AFE GND stitching vias")
