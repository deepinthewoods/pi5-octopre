#!/usr/bin/env python3
"""Add split ground planes and, when requested, ground stitching to LONG_2L."""

from __future__ import annotations

import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"


def point(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I_MM(x, y)


def add_zone(board, layer, name, outline):
    zone = pcbnew.ZONE(board)
    zone.SetNet(board.FindNet("GND"))
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetLocalClearance(pcbnew.FromMM(0.18))
    zone.SetMinThickness(pcbnew.FromMM(0.18))
    zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    polygon = zone.Outline()
    polygon.NewOutline()
    for x, y in outline:
        polygon.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)


def add_stitch(board, x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point(x, y))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet("GND"))
    board.Add(via)


parser = argparse.ArgumentParser()
parser.add_argument("--stitch", action="store_true",
                    help="also add the reviewed coarse ground-stitch grid")
args = parser.parse_args()

board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)

for zone in list(board.Zones()):
    if zone.GetZoneName().startswith("GND_"):
        board.Delete(zone)

# Leave a full 1.0 mm copper-free score corridor.  The twenty controlled
# sacrificial bridges are the only copper crossing the break.
sections = {
    "AFE": ((100.25, 100.25), (184.50, 100.25),
            (184.50, 164.75), (100.25, 164.75)),
    "MAIN": ((185.50, 100.25), (289.75, 100.25),
             (289.75, 164.75), (185.50, 164.75)),
}
for section, outline in sections.items():
    add_zone(board, pcbnew.F_Cu, f"GND_{section}_TOP", outline)
    add_zone(board, pcbnew.B_Cu, f"GND_{section}_BOTTOM", outline)

if args.stitch:
    # A conservative 15 mm grid, offset from the routed break and outer edge.
    # KiCad DRC is run after insertion; any site obstructed by signal copper is
    # removed by the validation/repair pass rather than forced into the plane.
    existing = {(round(pcbnew.ToMM(item.GetPosition().x), 2),
                 round(pcbnew.ToMM(item.GetPosition().y), 2))
                for item in board.GetTracks()
                if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == "GND"}
    for x0, x1 in ((104.0, 181.0), (189.0, 286.0)):
        x = x0
        while x <= x1 + 0.01:
            for y in (105.5, 120.5, 135.5, 150.5, 160.5):
                key = (round(x, 2), round(y, 2))
                if key not in existing:
                    add_stitch(board, x, y)
            x += 15.0

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Filled {len(board.Zones())} split GND zones"
      + (" with coarse stitching" if args.stitch else ""))
