#!/usr/bin/env python3
"""Trial reroutes around the final three codec-area ground stitches."""

from pathlib import Path
import math

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def point(value):
    return pcbnew.VECTOR2I_MM(*value)


def key(start, end):
    return frozenset(((point(start).x, point(start).y),
                      (point(end).x, point(end).y)))


segments = (
    ("CTRL_WIPER_04", pcbnew.In2_Cu,
     (143.23, 78.53), (139.93, 81.78)),
    ("CTRL_WIPER_06", pcbnew.In2_Cu,
     (143.30, 78.87), (137.90, 84.22)),
    ("CTRL_WIPER_07", pcbnew.B_Cu,
     (141.05, 81.009999), (136.80, 85.21)),
    ("CTRL_WIPER_01", pcbnew.B_Cu,
     (140.12, 80.59), (136.22, 84.49)),
    ("CTRL_WIPER_03", pcbnew.In2_Cu,
     (139.75, 81.53), (132.15, 84.98)),
    ("CODEC2.CODEC2_LIN1_FILTERED", pcbnew.B_Cu,
     (123.3467, 71.9716), (117.8933, 71.9716)),
    ("CODEC2.CODEC2_RIN1_FILTERED", pcbnew.B_Cu,
     (118.9167, 72.7140), (119.4108, 72.2199)),
    ("CODEC2.CODEC2_RIN1_FILTERED", pcbnew.B_Cu,
     (119.4108, 72.2199), (123.2814, 72.2199)),
    ("CODEC3_I2C_SDA", pcbnew.In2_Cu,
     (119.4999, 71.7672), (120.95, 70.3171)),
    ("CODEC3_I2C_SDA", pcbnew.In2_Cu,
     (119.4999, 83.40), (119.4999, 71.7672)),
)

wanted = {(net, layer, key(start, end))
          for net, layer, start, end in segments}
removed = set()
for item in list(board.GetTracks()):
    if isinstance(item, pcbnew.PCB_VIA):
        continue
    item_key = (
        item.GetNetname(), item.GetLayer(),
        frozenset(((item.GetStart().x, item.GetStart().y),
                   (item.GetEnd().x, item.GetEnd().y))),
    )
    if item_key in wanted:
        board.Delete(item)
        removed.add(item_key)
if removed != wanted:
    missing = [(net, board.GetLayerName(layer))
               for net, layer, segment_key in wanted
               if (net, layer, segment_key) not in removed]
    raise RuntimeError(
        f"expected {len(wanted)} crossing segments, found {len(removed)}; "
        f"missing {missing}"
    )

via_positions = ((140.50, 81.55), (138.93, 81.60), (119.575, 71.90))
for position in via_positions:
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point(position))
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet("GND"))
    board.Add(via)


local_router.TRACK_WIDTH = 0.12


def add_polyline(net, layer, points):
    for start, end in zip(points, points[1:]):
        local_router.add_track(board, net, layer, start, end)


def bowed(net, layer, start, end, via_position, sign, window=0.85,
          offset=0.52):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    projection = max(0.0, min(
        length,
        (via_position[0] - start[0]) * ux
        + (via_position[1] - start[1]) * uy,
    ))
    before_distance = max(0.0, projection - window)
    after_distance = min(length, projection + window)
    before = (start[0] + ux * before_distance,
              start[1] + uy * before_distance)
    after = (start[0] + ux * after_distance,
             start[1] + uy * after_distance)
    centre = (start[0] + ux * projection,
              start[1] + uy * projection)
    waypoint = (centre[0] - sign * uy * offset,
                centre[1] + sign * ux * offset)
    add_polyline(net, layer, (start, before, waypoint, after, end))


# Coordinated bows keep the two close In2 wipers separated around C84.
bowed("CTRL_WIPER_04", pcbnew.In2_Cu,
      (143.23, 78.53), (139.93, 81.78), (140.50, 81.55), +1)
bowed("CTRL_WIPER_06", pcbnew.In2_Cu,
      (143.30, 78.87), (137.90, 84.22), (140.50, 81.55), -1)
bowed("CTRL_WIPER_07", pcbnew.B_Cu,
      (141.05, 81.009999), (136.80, 85.21), (140.50, 81.55), -1)

# The U4 ground transition sits between one bottom and one In2 wiper.
bowed("CTRL_WIPER_01", pcbnew.B_Cu,
      (140.12, 80.59), (136.22, 84.49), (138.93, 81.60), -1)
bowed("CTRL_WIPER_03", pcbnew.In2_Cu,
      (139.75, 81.53), (132.15, 84.98), (138.93, 81.60), +1)

# C6: move the two nearby junctions as a unit, while keeping the analog pair
# on B and the low-speed I2C branch on In2.
add_polyline("CODEC2.CODEC2_LIN1_FILTERED", pcbnew.B_Cu, (
    (123.3467, 71.9716), (120.30, 71.9716), (120.05, 71.45),
    (119.05, 71.45), (117.8933, 71.9716),
))
add_polyline("CODEC2.CODEC2_RIN1_FILTERED", pcbnew.B_Cu, (
    (118.9167, 72.7140), (119.60, 72.55), (123.2814, 72.2199),
))
add_polyline("CODEC3_I2C_SDA", pcbnew.In2_Cu, (
    (120.95, 70.3171), (119.00, 71.77),
))
add_polyline("CODEC3_I2C_SDA", pcbnew.In2_Cu, (
    (119.4999, 83.40), (118.95, 72.50), (119.00, 71.77),
))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added final HAT ground stitches and rerouted crossing traces")
