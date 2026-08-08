#!/usr/bin/env python3
"""Join disconnected filled islands of one LONG_2L B.Cu power zone.

The bridge is a 0.10 mm F.Cu jumper with one 0.60/0.30 mm via in each
island.  Existing pads, tracks, vias, and drilled holes are rasterized with a
conservative margin before the shortest legal jumper is selected.
"""

from __future__ import annotations

import argparse
import heapq
import math
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
RES = 0.125
X0, X1, Y0, Y1 = 100.0, 290.0, 100.0, 165.0


def cell(x, y):
    return round((x - X0) / RES), round((y - Y0) / RES)


def xy(ix, iy):
    return X0 + ix * RES, Y0 + iy * RES


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


parser = argparse.ArgumentParser()
parser.add_argument("zone_name")
args = parser.parse_args()

board = pcbnew.LoadBoard(str(BOARD_PATH))
zone = next((candidate for candidate in board.Zones()
             if candidate.GetZoneName() == args.zone_name), None)
if zone is None:
    raise SystemExit(f"zone not found: {args.zone_name}")
if zone.GetLayer() != pcbnew.B_Cu:
    raise SystemExit("island bridge currently supports B.Cu zones only")

filled = zone.GetFilledPolysList(pcbnew.B_Cu)
if filled.OutlineCount() < 2:
    raise SystemExit(f"{args.zone_name} has fewer than two filled islands")
if filled.OutlineCount() > 2:
    raise SystemExit(f"{args.zone_name} has more than two filled islands")

netcode = zone.GetNetCode()
occupied = [defaultdict(set), defaultdict(set)]
hole_forbidden = set()
layer_index = {pcbnew.B_Cu: 0, pcbnew.F_Cu: 1}


def mark_disc(layer, x, y, radius, owner):
    cx, cy = cell(x, y)
    reach = math.ceil(radius / RES)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            if (dx * RES) ** 2 + (dy * RES) ** 2 <= radius ** 2 + 1e-9:
                occupied[layer][(cx + dx, cy + dy)].add(owner)


def mark_segment(layer, a, b, radius, owner):
    steps = max(1, math.ceil(math.dist(a, b) / (RES / 2)))
    for index in range(steps + 1):
        ratio = index / steps
        mark_disc(layer, a[0] + (b[0] - a[0]) * ratio,
                  a[1] + (b[1] - a[1]) * ratio, radius, owner)


for footprint in board.GetFootprints():
    for pad in footprint.Pads():
        owner = pad.GetNetCode() or -1
        bounds = pad.GetBoundingBox()
        left = pcbnew.ToMM(bounds.GetX()) - 0.20
        right = pcbnew.ToMM(bounds.GetRight()) + 0.20
        top = pcbnew.ToMM(bounds.GetY()) - 0.20
        bottom = pcbnew.ToMM(bounds.GetBottom()) + 0.20
        for copper_layer, index in layer_index.items():
            if not pad.GetLayerSet().Contains(copper_layer):
                continue
            ix0, iy0 = cell(left, top)
            ix1, iy1 = cell(right, bottom)
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    occupied[index][(ix, iy)].add(owner)
        if pad.HasDrilledHole():
            p = pad.GetPosition()
            px, py = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            radius = max(pcbnew.ToMM(pad.GetDrillSizeX()),
                         pcbnew.ToMM(pad.GetDrillSizeY())) / 2 + 0.45
            cx, cy = cell(px, py)
            reach = math.ceil(radius / RES)
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1):
                    if (dx * RES) ** 2 + (dy * RES) ** 2 <= radius ** 2:
                        hole_forbidden.add((cx + dx, cy + dy))

for item in board.GetTracks():
    owner = item.GetNetCode() or -1
    if isinstance(item, pcbnew.PCB_VIA):
        p = item.GetPosition()
        for index in (0, 1):
            mark_disc(index, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                      pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + 0.20,
                      owner)
    else:
        a, b = item.GetStart(), item.GetEnd()
        mark_segment(layer_index[item.GetLayer()],
                     (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y)),
                     (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)),
                     pcbnew.ToMM(item.GetWidth()) / 2 + 0.20, owner)


def foreign_at(ix, iy, layer):
    return any(owner != netcode for owner in occupied[layer].get((ix, iy), ()))


def via_clear(ix, iy):
    if (ix, iy) in hole_forbidden:
        return False
    reach = math.ceil(0.50 / RES)
    for layer in (0, 1):
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx * RES) ** 2 + (dy * RES) ** 2 > 0.50 ** 2:
                    continue
                if foreign_at(ix + dx, iy + dy, layer):
                    return False
    return True


def island_candidates(outline):
    bounds = outline.BBox()
    ix0, iy0 = cell(pcbnew.ToMM(bounds.GetX()), pcbnew.ToMM(bounds.GetY()))
    ix1, iy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                     pcbnew.ToMM(bounds.GetBottom()))
    result = []
    for ix in range(ix0, ix1 + 1):
        for iy in range(iy0, iy1 + 1):
            x, y = xy(ix, iy)
            if outline.PointInside(point(x, y), 1) and via_clear(ix, iy):
                result.append((ix, iy))
    return result


starts = island_candidates(filled.COutline(0))
goals = set(island_candidates(filled.COutline(1)))
if not starts or not goals:
    raise SystemExit(f"no legal via sites for {args.zone_name}: "
                     f"{len(starts)} / {len(goals)}")

moves = (
    (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
    (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
    (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)),
)
queue = []
cost = {}
parent = {}
for node in starts:
    cost[node] = 0.0
    heapq.heappush(queue, (0.0, node))
end = None
while queue:
    _, current = heapq.heappop(queue)
    if current in goals:
        end = current
        break
    ix, iy = current
    for dx, dy, step in moves:
        neighbor = ix + dx, iy + dy
        x, y = xy(*neighbor)
        if x < X0 + 0.45 or x > X1 - 0.45 \
                or y < Y0 + 0.45 or y > Y1 - 0.45:
            continue
        if foreign_at(*neighbor, 1):
            continue
        if dx and dy and (foreign_at(ix + dx, iy, 1)
                          or foreign_at(ix, iy + dy, 1)):
            continue
        new_cost = cost[current] + step
        if new_cost >= cost.get(neighbor, math.inf):
            continue
        cost[neighbor] = new_cost
        parent[neighbor] = current
        heapq.heappush(queue, (new_cost, neighbor))
if end is None:
    raise SystemExit(f"no legal F.Cu island bridge for {args.zone_name}")

path = [end]
while path[-1] in parent:
    path.append(parent[path[-1]])
path.reverse()
net = board.FindNet(zone.GetNetname())
for endpoint in (path[0], path[-1]):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point(*xy(*endpoint)))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)

nodes = [(xy(*node)[0], xy(*node)[1]) for node in path]
segment_start = nodes[0]
previous = nodes[0]
direction = None
for current in nodes[1:]:
    new_direction = (round(current[0] - previous[0], 3),
                     round(current[1] - previous[1], 3))
    if direction is not None and new_direction != direction:
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(point(*segment_start))
        track.SetEnd(point(*previous))
        track.SetLayer(pcbnew.F_Cu)
        track.SetWidth(pcbnew.FromMM(0.10))
        track.SetNet(net)
        board.Add(track)
        segment_start = previous
    direction = new_direction
    previous = current
track = pcbnew.PCB_TRACK(board)
track.SetStart(point(*segment_start))
track.SetEnd(point(*previous))
track.SetLayer(pcbnew.F_Cu)
track.SetWidth(pcbnew.FromMM(0.10))
track.SetNet(net)
board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Bridged {args.zone_name} with {len(path)} grid nodes")
