#!/usr/bin/env python3
"""Stitch overlapping LONG_2L same-net F.Cu/B.Cu power-zone islands."""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
RES = 0.125
X0, Y0 = 100.0, 100.0


def cell(x, y):
    return round((x - X0) / RES), round((y - Y0) / RES)


def xy(ix, iy):
    return X0 + ix * RES, Y0 + iy * RES


board = pcbnew.LoadBoard(str(BOARD_PATH))
front = next(zone for zone in board.Zones()
             if zone.GetZoneName() == "PWR_CODEC_D_F")
backs = [zone for zone in board.Zones()
         if zone.GetZoneName() in {"PWR_CODEC_D_U5", "PWR_CODEC_D_U8"}]
net = front.GetNet()
netcode = front.GetNetCode()
front_fill = front.GetFilledPolysList(pcbnew.F_Cu)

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
        box = (
            pcbnew.ToMM(bounds.GetX()) - 0.20,
            pcbnew.ToMM(bounds.GetRight()) + 0.20,
            pcbnew.ToMM(bounds.GetY()) - 0.20,
            pcbnew.ToMM(bounds.GetBottom()) + 0.20,
        )
        for copper, index in layers.items():
            if not pad.GetLayerSet().Contains(copper):
                continue
            ix0, iy0 = cell(box[0], box[2])
            ix1, iy1 = cell(box[1], box[3])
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
        for index in (0, 1):
            mark_disc(index, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                      pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + 0.20,
                      owner)
    else:
        a, b = item.GetStart(), item.GetEnd()
        mark_segment(layers[item.GetLayer()],
                     (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y)),
                     (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)),
                     pcbnew.ToMM(item.GetWidth()) / 2 + 0.20, owner)


def legal_via(ix, iy):
    if (ix, iy) in holes:
        return False
    reach = math.ceil(0.50 / RES)
    for layer in (0, 1):
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if (dx * RES) ** 2 + (dy * RES) ** 2 > 0.50 ** 2:
                    continue
                owners = occupied[layer].get((ix + dx, iy + dy), ())
                if any(owner != netcode for owner in owners):
                    return False
    return True


def inside_front(p):
    return any(front_fill.COutline(index).PointInside(p, 1)
               for index in range(front_fill.OutlineCount()))


def add_via(ix, iy):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*xy(ix, iy)))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)


def add_front_path(path):
    nodes = [xy(*node) for node in path]
    segment_start = nodes[0]
    previous = nodes[0]
    direction = None
    for current in nodes[1:]:
        next_direction = (round(current[0] - previous[0], 3),
                          round(current[1] - previous[1], 3))
        if direction is not None and next_direction != direction:
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(pcbnew.VECTOR2I_MM(*segment_start))
            track.SetEnd(pcbnew.VECTOR2I_MM(*previous))
            track.SetLayer(pcbnew.F_Cu)
            track.SetWidth(pcbnew.FromMM(0.10))
            track.SetNet(net)
            board.Add(track)
            segment_start = previous
        direction = next_direction
        previous = current
    if segment_start != previous:
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pcbnew.VECTOR2I_MM(*segment_start))
        track.SetEnd(pcbnew.VECTOR2I_MM(*previous))
        track.SetLayer(pcbnew.F_Cu)
        track.SetWidth(pcbnew.FromMM(0.10))
        track.SetNet(net)
        board.Add(track)


def bridge_to_front(starts):
    """Return a short F.Cu path from a legal B-zone via site to F fill."""
    goals = set()
    bounds = front_fill.BBox()
    ix0, iy0 = cell(pcbnew.ToMM(bounds.GetX()), pcbnew.ToMM(bounds.GetY()))
    ix1, iy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                     pcbnew.ToMM(bounds.GetBottom()))
    for ix in range(ix0, ix1 + 1):
        for iy in range(iy0, iy1 + 1):
            p = pcbnew.VECTOR2I_MM(*xy(ix, iy))
            owners = occupied[1].get((ix, iy), ())
            if inside_front(p) and not any(owner != netcode for owner in owners):
                goals.add((ix, iy))
    moves = (
        (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
        (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)),
    )
    queue = []
    cost = {}
    parent = {}
    for start in starts:
        cost[start] = 0.0
        heapq.heappush(queue, (0.0, start))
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
            if x < 185.55 or x > 289.55 or y < 100.45 or y > 164.55:
                continue
            owners = occupied[1].get(neighbor, ())
            if any(owner != netcode for owner in owners):
                continue
            if dx and dy:
                orthogonal = (
                    occupied[1].get((ix + dx, iy), ()),
                    occupied[1].get((ix, iy + dy), ()),
                )
                if any(any(owner != netcode for owner in group)
                       for group in orthogonal):
                    continue
            new_cost = cost[current] + step
            if new_cost >= cost.get(neighbor, math.inf):
                continue
            cost[neighbor] = new_cost
            parent[neighbor] = current
            heapq.heappush(queue, (new_cost, neighbor))
    if end is None:
        return None
    path = [end]
    while path[-1] in parent:
        path.append(parent[path[-1]])
    path.reverse()
    # Reject a board-scale detour; codec island stitches must remain local.
    if len(path) > 500:
        print(f"Rejected {len(path)}-node codec island detour")
        return None
    return path


added = 0
existing_vias = [item for item in board.GetTracks()
                 if isinstance(item, pcbnew.PCB_VIA)
                 and item.GetNetCode() == netcode]
for back in backs:
    fill = back.GetFilledPolysList(pcbnew.B_Cu)
    for outline_index in range(fill.OutlineCount()):
        outline = fill.COutline(outline_index)
        if any(outline.PointInside(via.GetPosition(), 1)
               and inside_front(via.GetPosition()) for via in existing_vias):
            continue
        bounds = outline.BBox()
        ix0, iy0 = cell(pcbnew.ToMM(bounds.GetX()), pcbnew.ToMM(bounds.GetY()))
        ix1, iy1 = cell(pcbnew.ToMM(bounds.GetRight()),
                         pcbnew.ToMM(bounds.GetBottom()))
        candidates = []
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                p = pcbnew.VECTOR2I_MM(*xy(ix, iy))
                if outline.PointInside(p, 1) and inside_front(p) \
                        and legal_via(ix, iy):
                    candidates.append((ix, iy))
        if candidates:
            # Prefer the middle of the legal overlap, away from either edge.
            sx = sum(value[0] for value in candidates) / len(candidates)
            sy = sum(value[1] for value in candidates) / len(candidates)
            ix, iy = min(candidates,
                         key=lambda value: (value[0] - sx) ** 2
                         + (value[1] - sy) ** 2)
            add_via(ix, iy)
        else:
            starts = []
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    p = pcbnew.VECTOR2I_MM(*xy(ix, iy))
                    if outline.PointInside(p, 1) and legal_via(ix, iy):
                        starts.append((ix, iy))
            path = bridge_to_front(starts)
            if not path:
                print(f"No local stitch for {back.GetZoneName()} island "
                      f"{outline_index}: {len(starts)} legal B.Cu sites")
                continue
            ix, iy = path[0]
            add_via(ix, iy)
            add_front_path(path)
        added += 1
        mark_disc(0, *xy(ix, iy), 0.50, netcode)
        mark_disc(1, *xy(ix, iy), 0.50, netcode)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added {added} codec power-zone stitching vias")
