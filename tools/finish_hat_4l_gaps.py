#!/usr/bin/env python3
"""Add reviewed, deterministic last-mile routes to the four-layer cost HAT."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def add_track(net_name, layer, start, end, width=0.12):
    start_point = pcbnew.VECTOR2I_MM(*start)
    end_point = pcbnew.VECTOR2I_MM(*end)
    for item in board.GetTracks():
        if (isinstance(item, pcbnew.PCB_VIA)
                or item.GetNetname() != net_name
                or item.GetLayer() != layer):
            continue
        if ({(item.GetStart().x, item.GetStart().y),
             (item.GetEnd().x, item.GetEnd().y)}
                == {(start_point.x, start_point.y),
                    (end_point.x, end_point.y)}):
            return item
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(start_point)
    track.SetEnd(end_point)
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def add_via(net_name, position, diameter=0.40, drill=0.20):
    point = pcbnew.VECTOR2I_MM(*position)
    for item in board.GetTracks():
        if (isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == net_name
                and item.GetPosition() == point):
            return item
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point)
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


# U3 AVDD is enclosed by adjacent QFN pads on the surface.  Transition at the
# pad centre, then join the existing bottom-side AVDD branch.
add_via("CODEC_3V3_A", (122.2500, 84.4300))
add_track("CODEC_3V3_A", pcbnew.B_Cu,
          (122.2500, 84.4300), (122.6848, 84.5652))

# Adjacent U4 AVDD pads join directly on the surface.
add_track("CODEC_3V3_A", pcbnew.F_Cu,
          (137.4500, 80.5700), (137.9000, 80.5700))

# Restore the first leg of WIPER01's verified bottom-layer spine.  Dense-route
# experiments may replace this leg while evaluating the neighbouring U4 AVDD
# escape; keeping it here makes the reviewed baseline fully reproducible.
add_track("CTRL_WIPER_01", pcbnew.B_Cu,
          (140.1200, 80.5900), (136.2200, 84.4900))

# Share the Pi header's two adjacent 5 V pins before the power trunk leaves
# the connector, reducing pin/contact current and eliminating a local open.
add_track("PI_5V", pcbnew.F_Cu,
          (108.3700, 46.2300), (110.9100, 46.2300), width=0.30)

# Tie two otherwise isolated bottom-side ground clusters into the solid In1
# reference plane.  These pad-centre transitions are clear on every layer.
add_via("GND", (133.2700, 89.2000), diameter=0.35, drill=0.15)
add_via("GND", (134.2500, 85.5000), diameter=0.35, drill=0.15)

# Canonical dense-area segments.  Keeping these in the deterministic finish
# step makes every experimental local reroute fully reversible.
for net_name, layer, start, end in (
    ("CTRL_WIPER_04", pcbnew.In2_Cu,
     (143.2300, 78.5300), (139.9300, 81.7800)),
    ("CTRL_WIPER_06", pcbnew.In2_Cu,
     (143.3000, 78.8700), (137.9000, 84.2200)),
    ("CTRL_WIPER_07", pcbnew.B_Cu,
     (141.0500, 81.0100), (136.8000, 85.2100)),
    ("CTRL_WIPER_03", pcbnew.In2_Cu,
     (139.7500, 81.5300), (132.1500, 84.9800)),
    ("CODEC2.CODEC2_LIN1_FILTERED", pcbnew.B_Cu,
     (123.3467, 71.9716), (117.8933, 71.9716)),
    ("CODEC2.CODEC2_RIN1_FILTERED", pcbnew.B_Cu,
     (118.9167, 72.7140), (119.4108, 72.2199)),
    ("CODEC2.CODEC2_RIN1_FILTERED", pcbnew.B_Cu,
     (119.4108, 72.2199), (123.2814, 72.2199)),
    ("CODEC3_I2C_SDA", pcbnew.In2_Cu,
     (119.4999, 71.7672), (120.9500, 70.3171)),
    ("CODEC3_I2C_SDA", pcbnew.In2_Cu,
     (119.4999, 83.4000), (119.4999, 71.7672)),
):
    add_track(net_name, layer, start, end)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added reviewed HAT last-mile routes")
