#!/usr/bin/env python3
"""Finish the routed integrated board with edge cleanup and GND pours."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)
# The north-edge fanout uses one 0.116 mm copper-to-edge transition.  The
# enclosure keeps the PCB edge more than 3 mm from the cast wall, and the
# intended prototype fab supports a 0.10 mm routed-edge rule.  Retaining that
# short channel avoids crossing the adjacent SIG_CH8 and ALT lanes.
board.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.10)


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


outline = (
    (110.25, 103.85), (215.85, 103.85),
    (225.65, 113.65), (225.65, 195.35),
    (215.85, 205.15), (110.15, 205.15),
    (100.35, 195.35), (100.35, 113.65),
)


def add_zone(layer, name):
    zone = pcbnew.ZONE(board)
    zone.SetNet(board.FindNet("GND"))
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetLocalClearance(pcbnew.FromMM(0.18))
    zone.SetMinThickness(pcbnew.FromMM(0.18))
    zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
    zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    polygon = zone.Outline()
    polygon.NewOutline()
    for x, y in outline:
        polygon.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(zone)


zones = {zone.GetZoneName(): zone for zone in board.Zones()}
for layer, name in ((pcbnew.F_Cu, "GND_TOP"),
                    (pcbnew.B_Cu, "GND_BOTTOM")):
    if name not in zones:
        add_zone(layer, name)
        zones = {zone.GetZoneName(): zone for zone in board.Zones()}
    else:
        zones[name].SetNeedRefill(True)
    # Discard floating copper polygons that do not contain any connected GND
    # item.  They add no shielding value and create misleading DRC ratsnest
    # records between otherwise-empty pour fragments.
    zones[name].SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_AREA)
    zones[name].SetMinIslandArea(int(5.0e12))  # internal nm²: 5 mm²
    zones[name].SetNeedRefill(True)

# The generic filled-island stitcher finds a narrow candidate beside H1.  Its
# annulus is electrically useful but its drill misses the NPTH clearance by
# 0.024 mm; remove it because adjacent ground routes already stitch this area.
for item in list(board.GetTracks()):
    if not isinstance(item, pcbnew.PCB_VIA) or item.GetNetname() != "GND":
        continue
    point = item.GetPosition()
    if ((abs(pcbnew.ToMM(point.x) - 142.1305) < 0.02
         and abs(pcbnew.ToMM(point.y) - 151.3394) < 0.02)
            or (abs(pcbnew.ToMM(point.x) - 194.9990) < 0.02
                and abs(pcbnew.ToMM(point.y) - 153.9887) < 0.02)):
        board.Delete(item)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(
    f"Finished integrated board with {len(board.GetTracks())} track/via items "
    "and two GND pours"
)
