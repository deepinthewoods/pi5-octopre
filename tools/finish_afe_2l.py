#!/usr/bin/env python3
"""Finish the two-layer AFE with ground-rich pours on both sides."""

import argparse
from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument(
    "--board",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb",
)
args = parser.parse_args()
BOARD_PATH = args.board.resolve()
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add_zone(net, layer, name):
    zone = pcbnew.ZONE(board)
    zone.SetNet(net)
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetLocalClearance(pcbnew.FromMM(0.2))
    zone.SetMinThickness(pcbnew.FromMM(0.2))
    zone.SetThermalReliefGap(pcbnew.FromMM(0.3))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.3))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((100.30, 44.30), (184.70, 44.30),
                 (184.70, 99.70), (100.30, 99.70)):
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)


# With no internal plane, both sides use full-board ground pours. Short local
# signal placement and frequent ground stitching are essential on this build.
gnd = board.FindNet("GND")
zones = {zone.GetZoneName(): zone for zone in board.Zones()}
for layer, name in (
    (pcbnew.F_Cu, "GND_TOP"),
    (pcbnew.B_Cu, "GND_BOTTOM"),
):
    if name in zones:
        zones[name].SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        zones[name].SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        zones[name].SetNeedRefill(True)
    else:
        add_zone(gnd, layer, name)

for zone in board.Zones():
    if zone.GetNetname() == "GND":
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        zone.SetNeedRefill(True)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Finished two-layer AFE with {len(board.GetTracks())} track/via items and two GND zones")
