#!/usr/bin/env python3
"""Close HAT ground islands, power distribution, and two local signal joins.

Run after importing ``hat_routed.ses`` and after ``stitch_hat_ground.py`` and
``stitch_hat_zone_islands.py``.  The follow-up ``route_hat_remaining.py``
closes DAC data, BCLK, and codec-1 SCL around this fixed copper.
"""

from pathlib import Path
import math

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def add_track(net_name, layer, start, end, width=0.16):
    if math.hypot(end[0] - start[0], end[1] - start[1]) < 0.001:
        return
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def add_path(net_name, layer, points, width=0.16):
    for start, end in zip(points, points[1:]):
        add_track(net_name, layer, start, end, width)


def add_via(net_name, point, diameter=0.35, drill=0.15):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*point))
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


# The header keepout protects In2 signal tracks and pours.  A GND stitching
# via is intentionally permitted because its only inner connection is In1.
header_keepout = next(
    zone for zone in board.Zones()
    if zone.GetZoneName() == "PI_HEADER_IN2_ESCAPE_KEEP_OUT"
)
header_keepout.SetDoNotAllowVias(False)

# Exact local-pour stitches.  Five other isolated islands are handled by
# stitch_hat_zone_islands.py.  The 0.35/0.15 mm vias fit the three trapped
# islands; all others retain the more conservative 0.45/0.20 mm geometry.
for x, y, diameter, drill in (
    (128.000, 58.050, 0.45, 0.20),
    (121.800, 56.470, 0.45, 0.20),
    (132.625, 68.500, 0.45, 0.20),
    (138.525, 64.500, 0.45, 0.20),
    (130.100, 51.294, 0.45, 0.20),
    (136.217, 86.563, 0.35, 0.15),
    (135.572, 71.508, 0.35, 0.15),
    (126.192, 68.876, 0.35, 0.15),
):
    add_via("GND", (x, y), diameter, drill)

# Give every disconnected codec-digital component access to a continuous In2
# distribution pour.  In1 remains an uninterrupted GND plane.
for layer, points in (
    (pcbnew.F_Cu, ((136.100, 85.325), (136.100, 84.430),
                  (136.050, 84.430))),
    (pcbnew.B_Cu, ((134.959, 86.834), (134.909, 86.834))),
    (pcbnew.B_Cu, ((134.1196, 72.2696), (134.8196, 72.2696),
                  (134.9196, 72.3696), (135.3196, 72.3696),
                  (135.475, 72.500))),
    (pcbnew.F_Cu, ((134.525, 71.900), (134.675, 71.900),
                  (135.175, 72.400), (135.375, 72.400),
                  (135.475, 72.500))),
    (pcbnew.B_Cu, ((136.8773, 73.7523), (136.8273, 73.7523))),
):
    add_path("CODEC_3V3_D", layer, points)

for point in ((136.050, 84.430), (134.909, 86.834),
              (135.475, 72.500), (136.8273, 73.7523)):
    add_via("CODEC_3V3_D", point)

digital_zone = pcbnew.ZONE(board)
outline = digital_zone.Outline()
outline.NewOutline()
for x, y in ((100.30, 44.30), (164.70, 44.30),
             (164.70, 99.70), (100.30, 99.70)):
    outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
digital_zone.SetNet(board.FindNet("CODEC_3V3_D"))
digital_zone.SetLayer(pcbnew.In2_Cu)
digital_zone.SetZoneName("CODEC_3V3_D_IN2_DISTRIBUTION")
digital_zone.SetAssignedPriority(1)
digital_zone.SetLocalClearance(pcbnew.FromMM(0.10))
digital_zone.SetMinThickness(pcbnew.FromMM(0.15))
digital_zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
digital_zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
board.Add(digital_zone)

# Codec-1 ADCVREF escapes upward, changes layer, then returns to the existing
# upper-left branch without crossing the dense QFN fanout.
add_path(
    "CODEC1.CODEC1_ADCVREF", pcbnew.F_Cu,
    ((136.550, 65.570), (136.550, 65.370), (136.850, 65.070),
     (136.900, 65.070), (136.950, 65.020), (137.050, 65.020),
     (137.350, 64.720), (137.500, 64.720), (138.400, 63.820),
     (138.400, 63.770), (138.450, 63.720), (138.450, 63.620),
     (138.500, 63.570), (138.500, 63.220), (138.600, 63.120)),
)
add_path(
    "CODEC1.CODEC1_ADCVREF", pcbnew.F_Cu,
    ((134.3538, 63.1288), (134.2538, 63.1288)),
)
for point in ((138.600, 63.120), (134.2538, 63.1288)):
    add_via("CODEC1.CODEC1_ADCVREF", point)
add_path(
    "CODEC1.CODEC1_ADCVREF", pcbnew.B_Cu,
    ((138.600, 63.120), (138.550, 63.120), (138.450, 63.020),
     (138.450, 62.920), (137.950, 62.420), (137.950, 62.220),
     (137.650, 61.920), (136.850, 61.920), (136.750, 62.020),
     (136.650, 62.020), (136.550, 62.120), (136.350, 62.120),
     (136.250, 62.220), (136.150, 62.220), (136.050, 62.320),
     (135.950, 62.320), (135.850, 62.420), (135.750, 62.420),
     (135.650, 62.520), (135.550, 62.520), (135.450, 62.620),
     (135.250, 62.620), (135.150, 62.720), (135.050, 62.720),
     (134.950, 62.820), (134.850, 62.820), (134.750, 62.920),
     (134.650, 62.920), (134.550, 63.020), (134.450, 63.020),
     (134.350, 63.120), (134.2538, 63.1288)),
)

# The two analog-rail fragments are adjacent; join them on B.Cu.
add_path("CODEC_3V3_A", pcbnew.B_Cu,
         ((137.0213, 69.5287), (136.6713, 69.8787)))
add_path("CODEC_3V3_A", pcbnew.F_Cu,
         ((136.550, 70.625), (136.700, 70.625)))
for point in ((136.6713, 69.8787), (136.700, 70.625)):
    add_via("CODEC_3V3_A", point)
add_path("CODEC_3V3_A", pcbnew.B_Cu,
         ((136.6713, 69.8787), (136.670, 70.580),
          (136.700, 70.625)))

# Move duplicated long identification strings away from the official left
# notch.  The compact rear identifier remains at the board's lower edge.
for item in board.GetDrawings():
    if not isinstance(item, pcbnew.PCB_TEXT):
        continue
    if item.GetText() == "PI HAT 8x2 AUDIO":
        item.SetPosition(pcbnew.VECTOR2I_MM(125.0, 96.0))
    elif item.GetText() == "R1  2026-08":
        item.SetPosition(pcbnew.VECTOR2I_MM(125.0, 97.3))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Finished HAT fixed copper, local ground stitches, and power pour")
