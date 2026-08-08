#!/usr/bin/env python3
"""Add the local B.Cu codec-digital pours used on LONG_2L."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"


def add_zone(board, name, netname, outline, layer=pcbnew.B_Cu):
    zone = pcbnew.ZONE(board)
    zone.SetNet(board.FindNet(netname))
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetAssignedPriority(2)
    zone.SetLocalClearance(pcbnew.FromMM(0.10))
    zone.SetMinThickness(pcbnew.FromMM(0.10))
    zone.SetThermalReliefGap(pcbnew.FromMM(0.20))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.20))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    polygon = zone.Outline()
    polygon.NewOutline()
    for x, y in outline:
        polygon.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)


board = pcbnew.LoadBoard(str(BOARD_PATH))
for zone in list(board.Zones()):
    if zone.GetZoneName().startswith("PWR_"):
        board.Delete(zone)

# Local digital-supply copper at the two codec corners that cannot be reached
# by another track without disturbing the completed clocks and serial audio.
# Unconnected fragments are discarded by KiCad's island removal, so these
# polygons do not leave floating copper among the analogue inputs.
add_zone(board, "PWR_CODEC_D_U5", "CODEC_3V3_D", (
    (191.0, 111.0), (218.0, 111.0), (218.0, 143.0),
    (191.0, 143.0),
))
add_zone(board, "PWR_CODEC_D_U8", "CODEC_3V3_D", (
    (222.0, 129.0), (245.0, 129.0), (245.0, 162.0),
    (222.0, 162.0),
))
add_zone(board, "PWR_CODEC_D_F", "CODEC_3V3_D", (
    (190.0, 110.0), (243.0, 110.0), (243.0, 161.0),
    (190.0, 161.0),
), pcbnew.F_Cu)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Filled local codec-digital B.Cu zones")
