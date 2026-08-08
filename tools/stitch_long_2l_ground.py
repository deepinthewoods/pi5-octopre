#!/usr/bin/env python3
"""Add only clearance-qualified ground stitching vias to LONG_2L."""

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
X0, Y0 = 100.0, 100.0

parser = argparse.ArgumentParser()
parser.add_argument("--islands-only", action="store_true")
parser.add_argument("--fine-vias", action="store_true")
parser.add_argument("--small-through-vias", action="store_true")
parser.add_argument("--bridge-islands", action="store_true")
args = parser.parse_args()
if args.small_through_vias:
    VIA_DIAMETER, VIA_DRILL, VIA_EXTRA_RADIUS = 0.45, 0.20, 0.14
elif args.fine_vias:
    VIA_DIAMETER, VIA_DRILL, VIA_EXTRA_RADIUS = 0.50, 0.25, 0.17
else:
    VIA_DIAMETER, VIA_DRILL, VIA_EXTRA_RADIUS = 0.60, 0.30, 0.22


def cell(x, y):
    return round((x - X0) / RES), round((y - Y0) / RES)


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")
gnd_code = gnd.GetNetCode()
occupied = [defaultdict(set), defaultdict(set)]
holes = set()
layers = {pcbnew.B_Cu: 0, pcbnew.F_Cu: 1}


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
        for copper, index in layers.items():
            if not pad.GetLayerSet().Contains(copper):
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
                        holes.add((cx + dx, cy + dy))

for item in board.GetTracks():
    owner = item.GetNetCode() or -1
    if isinstance(item, pcbnew.PCB_VIA):
        p = item.GetPosition()
        px, py = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        for index in (0, 1):
            mark_disc(index, px, py,
                      pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + 0.20,
                      owner)
        radius = pcbnew.ToMM(item.GetDrill()) / 2 + 0.45
        cx, cy = cell(px, py)
        reach = math.ceil(radius / RES)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx * RES) ** 2 + (dy * RES) ** 2 <= radius ** 2:
                    holes.add((cx + dx, cy + dy))
    else:
        a, b = item.GetStart(), item.GetEnd()
        mark_segment(layers[item.GetLayer()],
                     (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y)),
                     (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)),
                     pcbnew.ToMM(item.GetWidth()) / 2 + 0.20, owner)


def legal_via(x, y):
    ix, iy = cell(x, y)
    if (ix, iy) in holes:
        return False
    # Copper was already rasterized with a 0.20 mm envelope.  An additional
    # 0.22 mm search radius represents the 0.30 mm via annulus plus the
    # 0.10 mm board clearance without double-counting the full via diameter.
    reach = math.ceil(VIA_EXTRA_RADIUS / RES)
    for layer in (0, 1):
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx * RES) ** 2 + (dy * RES) ** 2 > VIA_EXTRA_RADIUS ** 2:
                    continue
                owners = occupied[layer].get((ix + dx, iy + dy), ())
                if any(owner != gnd_code for owner in owners):
                    return False
    return True


def filled_contains(zone, layer, p):
    fill = zone.GetFilledPolysList(layer)
    return any(fill.COutline(index).PointInside(p, 1)
               for index in range(fill.OutlineCount()))


pairs = []
for section in ("AFE", "MAIN"):
    front = next(zone for zone in board.Zones()
                 if zone.GetZoneName() == f"GND_{section}_TOP")
    back = next(zone for zone in board.Zones()
                if zone.GetZoneName() == f"GND_{section}_BOTTOM")
    pairs.append((front, back))

added = 0
if not args.islands_only:
    for x_start, x_end, front, back in (
            (102.5, 182.5, *pairs[0]),
            (187.5, 287.5, *pairs[1])):
        x = x_start
        while x <= x_end + 1e-9:
            y = 102.5
            while y <= 162.5 + 1e-9:
                p = point(x, y)
                if filled_contains(front, pcbnew.F_Cu, p) \
                        and filled_contains(back, pcbnew.B_Cu, p) \
                        and legal_via(x, y):
                    via = pcbnew.PCB_VIA(board)
                    via.SetPosition(p)
                    via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
                    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
                    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                    via.SetNet(gnd)
                    board.Add(via)
                    added += 1
                    mark_disc(0, x, y, VIA_DIAMETER / 2 + 0.20, gnd_code)
                    mark_disc(1, x, y, VIA_DIAMETER / 2 + 0.20, gnd_code)
                    holes.add(cell(x, y))
                y += 5.0
            x += 5.0

# The regular grid cannot land in many small B.Cu islands.  Give every such
# island one additional legal stitch wherever it overlaps the front plane.
known_ground_vias = [item for item in board.GetTracks()
                     if isinstance(item, pcbnew.PCB_VIA)
                     and item.GetNetCode() == gnd_code]
for front, back in pairs:
    front_fill = front.GetFilledPolysList(pcbnew.F_Cu)
    back_fill = back.GetFilledPolysList(pcbnew.B_Cu)
    for outline_index in range(back_fill.OutlineCount()):
        outline = back_fill.COutline(outline_index)
        if any(outline.PointInside(via.GetPosition(), 1)
               for via in known_ground_vias):
            continue
        bounds = outline.BBox()
        ix0, iy0 = cell(pcbnew.ToMM(bounds.GetX()), pcbnew.ToMM(bounds.GetY()))
        ix1, iy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                         pcbnew.ToMM(bounds.GetBottom()))
        candidates = []
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                x, y = X0 + ix * RES, Y0 + iy * RES
                p = point(x, y)
                if outline.PointInside(p, 1) \
                        and any(front_fill.COutline(index).PointInside(p, 1)
                                for index in range(front_fill.OutlineCount())) \
                        and legal_via(x, y):
                    candidates.append((x, y))
        if not candidates:
            continue
        sx = sum(candidate[0] for candidate in candidates) / len(candidates)
        sy = sum(candidate[1] for candidate in candidates) / len(candidates)
        x, y = min(candidates,
                   key=lambda candidate: (candidate[0] - sx) ** 2
                   + (candidate[1] - sy) ** 2)
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(point(x, y))
        via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
        via.SetDrill(pcbnew.FromMM(VIA_DRILL))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(gnd)
        board.Add(via)
        known_ground_vias.append(via)
        added += 1
        mark_disc(0, x, y, VIA_DIAMETER / 2 + 0.20, gnd_code)
        mark_disc(1, x, y, VIA_DIAMETER / 2 + 0.20, gnd_code)
        holes.add(cell(x, y))

if args.bridge_islands:
    moves = (
        (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
        (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)),
    )

    def foreign_bottom(ix, iy):
        return any(owner != gnd_code
                   for owner in occupied[0].get((ix, iy), ()))

    def add_bottom_path(path):
        nodes = [(X0 + ix * RES, Y0 + iy * RES) for ix, iy in path]
        segment_start = nodes[0]
        previous = nodes[0]
        direction = None
        for current in nodes[1:]:
            next_direction = (round(current[0] - previous[0], 3),
                              round(current[1] - previous[1], 3))
            if direction is not None and next_direction != direction:
                track = pcbnew.PCB_TRACK(board)
                track.SetStart(point(*segment_start))
                track.SetEnd(point(*previous))
                track.SetLayer(pcbnew.B_Cu)
                track.SetWidth(pcbnew.FromMM(0.15))
                track.SetNet(gnd)
                board.Add(track)
                segment_start = previous
            direction = next_direction
            previous = current
        if segment_start != previous:
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(point(*segment_start))
            track.SetEnd(point(*previous))
            track.SetLayer(pcbnew.B_Cu)
            track.SetWidth(pcbnew.FromMM(0.15))
            track.SetNet(gnd)
            board.Add(track)

    ground_vias = [item for item in board.GetTracks()
                   if isinstance(item, pcbnew.PCB_VIA)
                   and item.GetNetCode() == gnd_code]
    bridged = 0
    for front, back in pairs:
        front_fill = front.GetFilledPolysList(pcbnew.F_Cu)
        back_fill = back.GetFilledPolysList(pcbnew.B_Cu)
        goals = []
        bounds = front_fill.BBox()
        ix0, iy0 = cell(pcbnew.ToMM(bounds.GetX()), pcbnew.ToMM(bounds.GetY()))
        ix1, iy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                         pcbnew.ToMM(bounds.GetBottom()))
        for ix in range(ix0, ix1 + 1, 2):
            for iy in range(iy0, iy1 + 1, 2):
                x, y = X0 + ix * RES, Y0 + iy * RES
                p = point(x, y)
                if any(front_fill.COutline(index).PointInside(p, 1)
                       for index in range(front_fill.OutlineCount())) \
                        and legal_via(x, y):
                    goals.append((ix, iy))
        for outline_index in range(back_fill.OutlineCount()):
            outline = back_fill.COutline(outline_index)
            if any(outline.PointInside(via.GetPosition(), 1)
                   for via in ground_vias):
                continue
            bounds = outline.BBox()
            sx0, sy0 = cell(pcbnew.ToMM(bounds.GetX()),
                             pcbnew.ToMM(bounds.GetY()))
            sx1, sy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                             pcbnew.ToMM(bounds.GetBottom()))
            starts = []
            for ix in range(sx0, sx1 + 1):
                for iy in range(sy0, sy1 + 1):
                    if not foreign_bottom(ix, iy) \
                            and outline.PointInside(
                                point(X0 + ix * RES, Y0 + iy * RES), 1):
                        starts.append((ix, iy))
            if not starts:
                continue
            center = ((sx0 + sx1) / 2, (sy0 + sy1) / 2)
            local_goals = {
                goal for goal in goals
                if math.hypot(goal[0] - center[0], goal[1] - center[1])
                <= 12.0 / RES
            }
            if not local_goals:
                continue
            queue = []
            cost = {}
            parent = {}
            for start in starts:
                cost[start] = 0.0
                heapq.heappush(queue, (0.0, start))
            end = None
            while queue:
                _, current = heapq.heappop(queue)
                if current in local_goals:
                    end = current
                    break
                ix, iy = current
                for dx, dy, step in moves:
                    neighbor = ix + dx, iy + dy
                    x, y = X0 + neighbor[0] * RES, Y0 + neighbor[1] * RES
                    if x < 100.45 or x > 289.55 \
                            or y < 100.45 or y > 164.55 \
                            or 184.50 < x < 185.50:
                        continue
                    if foreign_bottom(*neighbor):
                        continue
                    if dx and dy and (foreign_bottom(ix + dx, iy)
                                      or foreign_bottom(ix, iy + dy)):
                        continue
                    new_cost = cost[current] + step
                    if new_cost >= cost.get(neighbor, math.inf):
                        continue
                    cost[neighbor] = new_cost
                    parent[neighbor] = current
                    heapq.heappush(queue, (new_cost, neighbor))
            if end is None:
                continue
            path = [end]
            while path[-1] in parent:
                path.append(parent[path[-1]])
            path.reverse()
            if len(path) > 160:
                continue
            add_bottom_path(path)
            x, y = X0 + end[0] * RES, Y0 + end[1] * RES
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(point(x, y))
            via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
            via.SetDrill(pcbnew.FromMM(VIA_DRILL))
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            via.SetNet(gnd)
            board.Add(via)
            ground_vias.append(via)
            holes.add(cell(x, y))
            bridged += 1
    added += bridged

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added {added} clearance-qualified GND stitching vias")
