#!/usr/bin/env python3
"""Add the four-layer HAT's solid In1 reference and ground-rich pours."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(4)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)


def add_zone(net, layer, name):
    zone = pcbnew.ZONE(board)
    zone.SetNet(net)
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetLocalClearance(pcbnew.FromMM(0.16))
    zone.SetMinThickness(pcbnew.FromMM(0.18))
    zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    # Never retain unreferenced copper fragments.  Besides confusing KiCad's
    # connectivity report, floating islands can capacitively collect digital
    # noise beside the codec and control fan-out.
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((100.30, 44.30), (164.70, 44.30),
                 (164.70, 104.70), (100.30, 104.70)):
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)


gnd = board.FindNet("GND")
zones = {zone.GetZoneName(): zone for zone in board.Zones()}
for layer, name in (
    (pcbnew.F_Cu, "GND_TOP"),
    (pcbnew.In1_Cu, "GND_PLANE_IN1"),
    (pcbnew.In2_Cu, "GND_PLANE_IN2"),
    (pcbnew.B_Cu, "GND_BOTTOM"),
):
    if name not in zones:
        add_zone(gnd, layer, name)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Finished four-layer HAT with {len(board.GetTracks())} track/via items and one solid GND plane")
