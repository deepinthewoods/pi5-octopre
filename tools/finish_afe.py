#!/usr/bin/env python3
"""Finish AFE copper with two solid internal planes and outer GND fills."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(4)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)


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


# In1 is the uninterrupted ground shield. In2 receives a ground-rich fill
# around low-risk routed copper; the outer pours reduce exposed loop area and
# give every edge-entry protection device a short return.
gnd = board.FindNet("GND")
zones = {zone.GetZoneName(): zone for zone in board.Zones()}
for layer, name in (
    (pcbnew.F_Cu, "GND_TOP"),
    (pcbnew.In1_Cu, "GND_PLANE_IN1"),
    (pcbnew.In2_Cu, "GND_PLANE_IN2"),
    (pcbnew.B_Cu, "GND_BOTTOM"),
):
    if name in zones:
        zones[name].SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        zones[name].SetNeedRefill(True)
    else:
        add_zone(gnd, layer, name)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Finished AFE copper with {len(board.GetTracks())} track/via items and four GND zones")
