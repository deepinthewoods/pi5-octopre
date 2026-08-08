#!/usr/bin/env python3
"""Deterministically maze-route the remaining LONG_2L signal gaps.

This is a conservative two-layer grid router for the small set of connections
left after the Freerouting draft is cleaned by KiCad DRC.  Existing copper and
pads are rasterized with manufacturing clearance, B.Cu has a strong cost
preference, and the score corridor is blocked except for already-routed links.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
# A 0.125 mm grid is fine enough to represent a legal 0.10 mm trace between
# objects at the board's 0.10 mm minimum clearance.  The original 0.25 mm grid
# incorrectly made a number of real routing channels disappear.
RES = 0.125
X0, X1, Y0, Y1 = 100.0, 290.0, 100.0, 165.0
LAYERS = (pcbnew.B_Cu, pcbnew.F_Cu)
LAYER_INDEX = {pcbnew.B_Cu: 0, pcbnew.F_Cu: 1}
INDEX_LAYER = {0: pcbnew.B_Cu, 1: pcbnew.F_Cu}
POWER = {
    "PI_5V", "PI_5V_FUSED", "PI_3V3", "CODEC_3V3_A",
    "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3", "AFE_9V",
    "AFE_9V_RAW", "AFE_9V_FUSED", "VREF", "PIP_3V3",
}
F_PREFERRED = {
    "LRCK", "CODEC3_I2C_SCL",
    "CTRL_WIPER_10", "CTRL_WIPER_12", "CTRL_WIPER_13",
    "CTRL_WIPER_14",
}


def cell(x, y):
    return round((x - X0) / RES), round((y - Y0) / RES)


def xy(ix, iy):
    return X0 + ix * RES, Y0 + iy * RES


def mm_point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def item_netname(item):
    return str(item.GetNetname())


def item_layers(item):
    if isinstance(item, pcbnew.PCB_VIA):
        return (0, 1)
    if isinstance(item, pcbnew.PCB_TRACK):
        return (LAYER_INDEX[item.GetLayer()],)
    return tuple(index for index, layer in INDEX_LAYER.items()
                 if item.GetLayerSet().Contains(layer))


def add_track(board, net, layer, start, end, width):
    if start == end:
        return None
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(mm_point(*start))
    track.SetEnd(mm_point(*end))
    track.SetLayer(layer)
    track.SetWidth(pcbnew.FromMM(width))
    track.SetNet(net)
    board.Add(track)
    return track


def add_via(board, net, position):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(mm_point(*position))
    via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)
    return via


parser = argparse.ArgumentParser()
parser.add_argument("report", type=Path)
parser.add_argument("--max", type=int, default=999,
                    help="maximum missing-connection pairs to attempt")
parser.add_argument("--exclude-power", action="store_true",
                    help="leave wide power nets for the conservative pass")
parser.add_argument("--only-net", action="append", default=[],
                    help="route only the named net (repeatable)")
parser.add_argument("--use-pad-escapes", action="store_true",
                    help="start at an existing straight escape from an open pad")
parser.add_argument("--tight", action="store_true",
                    help="use exact-rule routing envelopes for final congested links")
parser.add_argument("--small-vias", action="store_true",
                    help="use JLC-compatible 0.45/0.20 mm vias on a final congested link")
args = parser.parse_args()

# The normal pass keeps an extra 0.05 mm beyond the board's 0.10 mm copper
# clearance.  The final congested-link pass can use the exact 0.10 mm rule plus
# the new trace half-width; every result is still accepted only after KiCad DRC.
COPPER_MARGIN = 0.15 if args.tight else 0.20
VIA_DIAMETER, VIA_DRILL = ((0.45, 0.20) if args.small_vias else (0.60, 0.30))
HOLE_MARGIN = (0.31 if args.small_vias else 0.36) if args.tight else 0.45
VIA_ROUTE_RADIUS = (0.38 if args.small_vias else 0.45) if args.tight else 0.48

board = pcbnew.LoadBoard(str(BOARD_PATH))
report = json.loads(args.report.read_text(encoding="utf-8"))
items = {item.m_Uuid.AsString(): item for item in board.GetTracks()}
for fp in board.GetFootprints():
    for pad in fp.Pads():
        items[pad.m_Uuid.AsString()] = pad

# Each occupied grid cell stores the net codes whose expanded copper/pad
# envelopes touch it.  A route may traverse its own net but no other owner.
occupied = [defaultdict(set), defaultdict(set)]
hole_forbidden = set()


def mark_disc(layer_index, x, y, radius, owner):
    cx, cy = cell(x, y)
    reach = math.ceil(radius / RES)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            if (dx * RES) ** 2 + (dy * RES) ** 2 <= radius ** 2 + 1e-9:
                occupied[layer_index][(cx + dx, cy + dy)].add(owner)


def mark_segment(layer_index, a, b, radius, owner):
    length = math.dist(a, b)
    steps = max(1, math.ceil(length / (RES / 2)))
    for index in range(steps + 1):
        ratio = index / steps
        mark_disc(layer_index,
                  a[0] + (b[0] - a[0]) * ratio,
                  a[1] + (b[1] - a[1]) * ratio,
                  radius, owner)


# Pads are represented by their bounding rectangles expanded for trace width
# and clearance.  The default remains deliberately conservative; --tight is
# reserved for a final link that is immediately checked by KiCad DRC.
for fp in board.GetFootprints():
    for pad in fp.Pads():
        owner = pad.GetNetCode() if pad.GetNetCode() else -1
        bounds = pad.GetBoundingBox()
        local_clearance = pad.GetLocalClearance()
        expansion = max(
            COPPER_MARGIN,
            (pcbnew.ToMM(local_clearance) if local_clearance is not None else 0.0)
            + 0.07,
        )
        left = pcbnew.ToMM(bounds.GetX()) - expansion
        right = pcbnew.ToMM(bounds.GetRight()) + expansion
        top = pcbnew.ToMM(bounds.GetY()) - expansion
        bottom = pcbnew.ToMM(bounds.GetBottom()) + expansion
        for layer_index in item_layers(pad):
            ix0, iy0 = cell(left, top)
            ix1, iy1 = cell(right, bottom)
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    occupied[layer_index][(ix, iy)].add(owner)
        if pad.HasDrilledHole():
            p = pad.GetPosition()
            px, py = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            radius = max(pcbnew.ToMM(pad.GetDrillSizeX()),
                         pcbnew.ToMM(pad.GetDrillSizeY())) / 2 + HOLE_MARGIN
            cx, cy = cell(px, py)
            reach = math.ceil(radius / RES)
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1):
                    if (dx * RES) ** 2 + (dy * RES) ** 2 <= radius ** 2:
                        hole_forbidden.add((cx + dx, cy + dy))

for item in board.GetTracks():
    owner = item.GetNetCode() if item.GetNetCode() else -1
    if isinstance(item, pcbnew.PCB_VIA):
        p = item.GetPosition()
        for layer_index in (0, 1):
            mark_disc(layer_index, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                      pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + COPPER_MARGIN,
                      owner)
    else:
        a, b = item.GetStart(), item.GetEnd()
        mark_segment(LAYER_INDEX[item.GetLayer()],
                     (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y)),
                     (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)),
                     pcbnew.ToMM(item.GetWidth()) / 2 + COPPER_MARGIN, owner)


def blocked(ix, iy, layer_index, netcode, extra_radius=0.0):
    x, y = xy(ix, iy)
    if x < X0 + 0.45 or x > X1 - 0.45 or y < Y0 + 0.45 or y > Y1 - 0.45:
        return True
    # No newly routed copper may cross the 1 mm score corridor.  Existing
    # sacrificial bridge copper is already in the net's connected component.
    if 184.50 < x < 185.50:
        return True
    # The base occupancy includes margin beyond the exact 0.10 mm rule.  Keep
    # width compensation geometric here so adjacent 0.45
    # mm-pitch codec pins can legally fan out in parallel.
    raster_radius = extra_radius
    reach = math.ceil(raster_radius / RES)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            if (dx * RES) ** 2 + (dy * RES) ** 2 > raster_radius ** 2 + 1e-9:
                continue
            owners = occupied[layer_index].get((ix + dx, iy + dy), ())
            if any(owner not in (netcode,) for owner in owners):
                return True
    return False


def via_clear(ix, iy, netcode):
    if (ix, iy) in hole_forbidden:
        return False
    for layer_index in (0, 1):
        reach = math.ceil(VIA_ROUTE_RADIUS / RES)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx * RES) ** 2 + (dy * RES) ** 2 > VIA_ROUTE_RADIUS ** 2:
                    continue
                owners = occupied[layer_index].get((ix + dx, iy + dy), ())
                if any(owner not in (netcode,) for owner in owners):
                    return False
    return True


# Clearance-checked 45 degree moves are needed to escape rotated SOIC/TSSOP
# pads.  A diagonal is accepted only when both adjacent orthogonal cells are
# also clear, preventing corner cutting and X-crossings through occupied cells.
moves = (
    (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
    (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
    (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)),
)


def route(netcode, netname, start_pos, start_layers, goal_pos, goal_layers,
          start_item, goal_item, width):
    sx, sy = cell(*start_pos)
    gx, gy = cell(*goal_pos)

    # Occupancy is calculated for a 0.10 mm trace.  Wider power routes reserve
    # the additional radius explicitly while searching.
    extra_radius = max(0.0, (width - 0.10) / 2)

    def is_blocked(ix, iy, layer):
        return blocked(ix, iy, layer, netcode, extra_radius)

    def lead_clear(position, ix, iy, layer, endpoint_item):
        endpoint = xy(ix, iy)
        steps = max(2, math.ceil(math.dist(position, endpoint) / 0.05))
        # The exact first point is already legal existing copper.  Test the
        # new lead immediately after it and at every subsequent sample.
        for index in range(1, steps + 1):
            ratio = index / steps
            px = position[0] + (endpoint[0] - position[0]) * ratio
            py = position[1] + (endpoint[1] - position[1]) * ratio
            if isinstance(endpoint_item, pcbnew.PAD):
                bounds = endpoint_item.GetBoundingBox()
                if (pcbnew.ToMM(bounds.GetX()) <= px <= pcbnew.ToMM(bounds.GetRight())
                        and pcbnew.ToMM(bounds.GetY()) <= py
                        <= pcbnew.ToMM(bounds.GetBottom())):
                    continue
            cx, cy = cell(px, py)
            if is_blocked(cx, cy, layer):
                return False
        return True

    starts = []
    goals = set()
    for layer in start_layers:
        for dx in range(-20, 21):
            for dy in range(-20, 21):
                ix, iy = sx + dx, sy + dy
                if not is_blocked(ix, iy, layer) \
                        and lead_clear(start_pos, ix, iy, layer, start_item):
                    starts.append((ix, iy, layer))
    for layer in goal_layers:
        for dx in range(-20, 21):
            for dy in range(-20, 21):
                ix, iy = gx + dx, gy + dy
                if not is_blocked(ix, iy, layer) \
                        and lead_clear(goal_pos, ix, iy, layer, goal_item):
                    goals.add((ix, iy, layer))
    if not starts or not goals:
        return None, 0
    queue = []
    cost = {}
    parent = {}
    for node in starts:
        cost[node] = 0.0
        heapq.heappush(queue, (0.0, node))
    expansions = 0
    while queue and expansions < 5_000_000:
        _, node = heapq.heappop(queue)
        current = cost.get(node)
        if current is None:
            continue
        if node in goals:
            path = [node]
            while node in parent:
                node = parent[node]
                path.append(node)
            return list(reversed(path)), expansions
        expansions += 1
        ix, iy, layer = node
        if netname in F_PREFERRED:
            layer_factor = 4.0 if layer == 0 else 1.0
        else:
            layer_factor = 1.0 if layer == 0 else 5.0
        for dx, dy, step in moves:
            nx, ny = ix + dx, iy + dy
            if is_blocked(nx, ny, layer):
                continue
            if dx and dy and (is_blocked(ix + dx, iy, layer)
                              or is_blocked(ix, iy + dy, layer)):
                continue
            neighbor = (nx, ny, layer)
            new_cost = current + step * layer_factor
            if new_cost >= cost.get(neighbor, math.inf):
                continue
            cost[neighbor] = new_cost
            parent[neighbor] = node
            heuristic = math.hypot(gx - nx, gy - ny)
            heapq.heappush(queue, (new_cost + heuristic, neighbor))
        other = 1 - layer
        if via_clear(ix, iy, netcode):
            neighbor = (ix, iy, other)
            new_cost = current + 28.0
            if new_cost < cost.get(neighbor, math.inf):
                cost[neighbor] = new_cost
                parent[neighbor] = node
                heapq.heappush(queue,
                               (new_cost + math.hypot(gx - ix, gy - iy), neighbor))
    return None, expansions


connections = []


def pad_escape(item, position):
    if not args.use_pad_escapes or not isinstance(item, pcbnew.PAD):
        return item, position
    pad_position = item.GetPosition()
    candidates = []
    for track in board.GetTracks():
        if isinstance(track, pcbnew.PCB_VIA) \
                or track.GetNetCode() != item.GetNetCode():
            continue
        if track.GetStart() == pad_position:
            endpoint = track.GetEnd()
        elif track.GetEnd() == pad_position:
            endpoint = track.GetStart()
        else:
            continue
        candidates.append((pcbnew.ToMM(track.GetLength()), track,
                           (pcbnew.ToMM(endpoint.x), pcbnew.ToMM(endpoint.y))))
    if not candidates:
        return item, position
    _, track, endpoint = max(candidates)
    return track, endpoint


for entry in report.get("unconnected_items", []):
    pair = entry.get("items", [])
    if len(pair) != 2:
        continue
    first = items.get(pair[0].get("uuid", ""))
    second = items.get(pair[1].get("uuid", ""))
    if first is None or second is None:
        continue
    netname = item_netname(first)
    if not netname or netname == "GND" or item_netname(second) != netname:
        continue
    if args.only_net and netname not in args.only_net:
        continue
    if args.exclude_power and netname in POWER:
        continue
    a = (float(pair[0]["pos"]["x"]), float(pair[0]["pos"]["y"]))
    b = (float(pair[1]["pos"]["x"]), float(pair[1]["pos"]["y"]))
    first, a = pad_escape(first, a)
    second, b = pad_escape(second, b)
    connections.append((math.dist(a, b), netname, first, second, a, b))

# Long/constrained trunks first, then short fanout repairs.
connections.sort(reverse=True, key=lambda value: value[0])
routed = 0
failed = []
for _, netname, first, second, a, b in connections[:args.max]:
    net = board.FindNet(netname)
    width = (0.50 if netname == "PI_5V" else
             0.15 if netname == "AFE_9V" else
             0.15 if netname == "CONTROL_3V3" else
             0.10 if netname == "CODEC_3V3_D" else
             0.25 if netname in POWER else 0.10)
    path, expansions = route(net.GetNetCode(), netname, a, item_layers(first), b,
                             item_layers(second), first, second, width)
    if not path:
        failed.append((netname, a, b, expansions))
        continue
    # Convert cell path to exact endpoints and merge collinear grid steps.
    nodes = [(xy(ix, iy)[0], xy(ix, iy)[1], layer)
             for ix, iy, layer in path]
    first_layer = nodes[0][2]
    created = []
    first_lead = add_track(board, net, INDEX_LAYER[first_layer],
                           a, nodes[0][:2], width)
    if first_lead:
        created.append(first_lead)
    segment_start = nodes[0]
    previous = nodes[0]
    previous_direction = None
    for current in nodes[1:]:
        if current[2] != previous[2]:
            created_item = add_track(board, net, INDEX_LAYER[previous[2]],
                                     segment_start[:2], previous[:2], width)
            if created_item:
                created.append(created_item)
            via = add_via(board, net, previous[:2])
            created.append(via)
            segment_start = current
            previous_direction = None
        else:
            direction = (round(current[0] - previous[0], 3),
                         round(current[1] - previous[1], 3))
            if previous_direction is not None and direction != previous_direction:
                created_item = add_track(board, net, INDEX_LAYER[previous[2]],
                                         segment_start[:2], previous[:2], width)
                if created_item:
                    created.append(created_item)
                segment_start = previous
            previous_direction = direction
        previous = current
    created_item = add_track(board, net, INDEX_LAYER[previous[2]],
                             segment_start[:2], previous[:2], width)
    if created_item:
        created.append(created_item)
    last_lead = add_track(board, net, INDEX_LAYER[previous[2]],
                          previous[:2], b, width)
    if last_lead:
        created.append(last_lead)

    # Reserve the new route for subsequent nets using the same expanded rules.
    for item in created:
        if isinstance(item, pcbnew.PCB_VIA):
            p = item.GetPosition()
            for layer_index in (0, 1):
                mark_disc(layer_index, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                          VIA_ROUTE_RADIUS, net.GetNetCode())
        else:
            sa, sb = item.GetStart(), item.GetEnd()
            mark_segment(LAYER_INDEX[item.GetLayer()],
                         (pcbnew.ToMM(sa.x), pcbnew.ToMM(sa.y)),
                         (pcbnew.ToMM(sb.x), pcbnew.ToMM(sb.y)),
                         width / 2 + COPPER_MARGIN, net.GetNetCode())
    routed += 1
    print(f"routed {netname} ({expansions} expansions)")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Routed {routed}/{min(len(connections), args.max)} repair pairs")
for netname, a, b, expansions in failed:
    print(f"FAILED {netname} {a}->{b} after {expansions} expansions")
