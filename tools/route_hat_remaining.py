#!/usr/bin/env python3
"""Route the last HAT point-to-point nets across all four signal layers.

This is a deterministic grid search around the already-routed board.  It is
intended to be run once, after the Freerouting session and power/ground finish
have been imported.  The 0.35/0.15 mm transition vias are within the HAT's
JLCPCB advanced-process constraints and are called out as filled/capped in the
fabrication notes.
"""

from __future__ import annotations

import argparse
import heapq
import math
from pathlib import Path

import pcbnew


LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.B_Cu)
TRACK_CLEARANCE_MARGIN = 0.22
VIA_CLEARANCE_MARGIN = 0.30
VIA_TRANSITION_COST = 12.0
TRACK_WIDTH = 0.16
VIA_DIAMETER = 0.35
VIA_DRILL = 0.15
MAX_VISITED = 600_000
ROUTES = {
    "CODEC_3V3_A": ((122.275, 69.525, pcbnew.B_Cu),
                     (124.5, 71.575, pcbnew.F_Cu)),
    "CODEC1.CODEC1_LIN2_DISABLED": ((135.07, 66.15, pcbnew.F_Cu),
                                      (141.475, 66.7, pcbnew.B_Cu)),
    "DAC_SD_CODEC1": ((137.9, 69.43, pcbnew.F_Cu),
                      (140.725, 73.6, pcbnew.F_Cu)),
    "BCLK_CODEC1_SOURCE": ((137.45, 69.43, pcbnew.F_Cu),
                           (132.675, 73.6, pcbnew.F_Cu)),
    "CODEC1_I2C_SCL": ((135.07, 68.85, pcbnew.F_Cu),
                       (134.475, 73.0, pcbnew.B_Cu)),
    "CODEC1_I2C_SDA": ((135.07, 68.4, pcbnew.F_Cu),
                       (131.2329, 70.0, pcbnew.F_Cu)),
    "CODEC1_ROUT1": ((138.93, 67.5, pcbnew.F_Cu),
                      (109.0, 79.2, pcbnew.F_Cu)),
    "CODEC2.CODEC2_RIN2_DISABLED": ((119.15, 65.57, pcbnew.F_Cu),
                                      (124.975, 68.3, pcbnew.B_Cu)),
    "BCLK": ((138.5176, 87.3436, pcbnew.F_Cu),
              (148.5, 97.5, pcbnew.F_Cu)),
    "MCLK_CODEC2": ((119.15, 69.43, pcbnew.F_Cu),
                     (144.025, 52.5, pcbnew.F_Cu)),
    "CODEC3.CODEC3_RIN1_FILTERED": ((120.77, 81.6, pcbnew.F_Cu),
                                      (118.625, 80.5, pcbnew.F_Cu)),
    "CODEC3.CODEC3_LIN2_DISABLED": ((120.77, 81.15, pcbnew.F_Cu),
                                      (127.175, 81.7, pcbnew.B_Cu)),
    "CODEC4.CODEC4_LIN2_DISABLED": ((135.07, 81.15, pcbnew.F_Cu),
                                      (141.475, 81.7, pcbnew.B_Cu)),
    "ADC_SD3_CODEC": ((138.93, 83.85, pcbnew.F_Cu),
                       (142.8, 89.125, pcbnew.B_Cu)),
    "CODEC4.CODEC4_VREF": ((140.7, 83.45, pcbnew.F_Cu),
                            (138.93, 82.95, pcbnew.F_Cu)),
    "CODEC4.CODEC4_RIN2_DISABLED": ((135.65, 80.57, pcbnew.F_Cu),
                                      (141.475, 83.3, pcbnew.B_Cu)),
    "PI_GPIO13": ((149.01, 48.77, pcbnew.B_Cu),
                  (119.175, 94.0, pcbnew.B_Cu)),
    "GND": ((139.0, 87.5, pcbnew.F_Cu),
            (137.0, 82.5, pcbnew.F_Cu)),
    "CODEC1_LOUT2": ((139.7159, 86.9146, pcbnew.In2_Cu),
                      (136.4919, 90.1386, pcbnew.In2_Cu)),
}

STAGED_ROUTES = {
    "CODEC1_I2C_SCL": (
        (135.07, 68.85, pcbnew.F_Cu),
        (134.0, 68.2, pcbnew.F_Cu),
        (134.0, 68.2, pcbnew.In2_Cu),
        (134.475, 73.0, pcbnew.B_Cu),
    ),
}

BRANCHED_ROUTES = {}


def item_on_layer(item, layer):
    if isinstance(item, pcbnew.PCB_VIA):
        return True
    if isinstance(item, pcbnew.PAD):
        if item.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            return True
        return item.GetLayerSet().Contains(layer)
    return item.GetLayer() == layer


def add_track(board, net, layer, start, end):
    if math.hypot(end[0] - start[0], end[1] - start[1]) < 0.005:
        return
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(TRACK_WIDTH))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net))
    board.Add(track)


def add_via(board, net, point):
    position = pcbnew.VECTOR2I_MM(*point)
    # A plated through-hole pad already joins the copper layers. Adding a via
    # at the same coordinate creates an illegal co-located drill and is never
    # electrically necessary.
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if (pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
                    and pad.GetNetname() == net
                    and pad.HitTest(position)):
                return
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(position)
    via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net))
    board.Add(via)


def simplify(points, tolerance=0.06):
    """Collapse collinear and grid-staircase points into stable polylines.

    The A* grid deliberately over-samples a legal path.  Passing hundreds of
    alternating 0.05 mm steps to Specctra can trigger Freerouting's recursive
    trace normalizer.  A small Ramer-Douglas-Peucker pass stays inside the
    router's excess clearance envelope while producing ordinary track runs.
    """
    result = [points[0]]
    for point in points[1:]:
        if len(result) > 1:
            a, b = result[-2], result[-1]
            cross = ((b[0] - a[0]) * (point[1] - b[1])
                     - (b[1] - a[1]) * (point[0] - b[0]))
            if abs(cross) < 1e-6:
                result[-1] = point
                continue
        result.append(point)
    if len(result) <= 2:
        return result

    def distance(point, start, end):
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        if abs(dx) + abs(dy) < 1e-12:
            return math.hypot(point[0] - start[0], point[1] - start[1])
        return abs(
            dy * point[0] - dx * point[1]
            + end[0] * start[1] - end[1] * start[0]
        ) / math.hypot(dx, dy)

    def reduce(segment):
        if len(segment) <= 2:
            return segment
        distances = [
            distance(point, segment[0], segment[-1])
            for point in segment[1:-1]
        ]
        maximum = max(distances)
        if maximum <= tolerance:
            return [segment[0], segment[-1]]
        split = distances.index(maximum) + 1
        return reduce(segment[:split + 1])[:-1] + reduce(segment[split:])

    return reduce(result)


def route(board, net, start, goal, pad=12.0, step=0.025):
    x0 = min(start[0], goal[0]) - pad
    y0 = min(start[1], goal[1]) - pad
    x1 = max(start[0], goal[0]) + pad
    y1 = max(start[1], goal[1]) + pad
    nx = round((x1 - x0) / step)
    ny = round((y1 - y0) / step)

    all_items = list(board.GetTracks()) + [
        pad for footprint in board.GetFootprints() for pad in footprint.Pads()
    ]
    keepouts = [zone for zone in board.Zones() if zone.GetIsRuleArea()]
    board_outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(board_outline)
    edge_items = [item for item in board.GetDrawings()
                  if item.GetLayer() == pcbnew.Edge_Cuts]
    obstacles = [
        item for item in all_items
        if item.GetNetname() != net
        and (isinstance(item, pcbnew.PAD) or item.GetNetCode() != 0)
    ] + keepouts
    layer_obstacles = [
        [item for item in obstacles if item_on_layer(item, layer)]
        for layer in LAYERS
    ]
    bin_size = 1.0

    def make_index(items, margin):
        index = {}
        inflate = pcbnew.FromMM(margin)
        for item in items:
            box = item.GetBoundingBox().GetInflated(inflate)
            ix0 = math.floor(pcbnew.ToMM(box.GetLeft()) / bin_size)
            ix1 = math.floor(pcbnew.ToMM(box.GetRight()) / bin_size)
            iy0 = math.floor(pcbnew.ToMM(box.GetTop()) / bin_size)
            iy1 = math.floor(pcbnew.ToMM(box.GetBottom()) / bin_size)
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    index.setdefault((ix, iy), []).append(item)
        return index

    # Candidate centre-line clearances include the new trace/via radius.  R3
    # retains the verified R2 0.10 mm copper clearance, so a 0.16 mm track
    # needs 0.18 mm around an obstacle shape.  The added vias are 0.35 mm,
    # giving a 0.275 mm obstacle-shape margin for copper clearance.
    layer_indexes = [
        make_index(items, max(0.30, TRACK_CLEARANCE_MARGIN + TRACK_WIDTH / 2))
        for items in layer_obstacles
    ]
    # Existing drills remain obstacles even on the same net; otherwise two
    # separately routed branches can place nearly co-located vias.
    existing_vias = [item for item in board.GetTracks()
                     if isinstance(item, pcbnew.PCB_VIA)]
    via_index = make_index(
        obstacles + existing_vias,
        max(0.48, VIA_CLEARANCE_MARGIN + VIA_DIAMETER / 2),
    )

    def nearby(index, point):
        px, py = pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)
        return index.get((math.floor(px / bin_size),
                          math.floor(py / bin_size)), ())

    track_cache = {}
    via_cache = {}

    def key(x, y, layer_index):
        return (round((x - x0) / step), round((y - y0) / step),
                layer_index)

    def xy(state):
        return (x0 + state[0] * step, y0 + state[1] * step)

    def track_safe(state):
        if state not in track_cache:
            point = pcbnew.VECTOR2I_MM(*xy(state))
            def hits_item(item):
                # KiCad's ZONE.HitTest() only detects the outline of a rule
                # area, not points inside its polygon. Treat the full rule
                # area as blocked or the grid search can illegally route an
                # inner-layer trace straight through a keepout.
                if isinstance(item, pcbnew.ZONE) and item.GetIsRuleArea():
                    return (item.Outline().Contains(point)
                            or item.HitTest(point, pcbnew.FromMM(0.18)))
                return item.HitTest(
                    point, pcbnew.FromMM(TRACK_CLEARANCE_MARGIN)
                )
            track_cache[state] = (
                board_outline.Contains(point)
                and not any(edge.HitTest(point, pcbnew.FromMM(0.38))
                            for edge in edge_items)
                and not any(hits_item(item) for item in
                            nearby(layer_indexes[state[2]], point))
            )
        return track_cache[state]

    def via_safe(state):
        point_key = state[:2]
        if point_key not in via_cache:
            point = pcbnew.VECTOR2I_MM(*xy(state))
            def hits_via_item(item):
                if isinstance(item, pcbnew.ZONE) and item.GetIsRuleArea():
                    return (item.Outline().Contains(point)
                            or item.HitTest(
                                point, pcbnew.FromMM(VIA_CLEARANCE_MARGIN)
                            ))
                return item.HitTest(
                    point, pcbnew.FromMM(VIA_CLEARANCE_MARGIN)
                )
            via_cache[point_key] = (
                board_outline.Contains(point)
                and not any(edge.HitTest(point, pcbnew.FromMM(0.52))
                            for edge in edge_items)
                and not any(hits_via_item(item)
                            for item in nearby(via_index, point))
            )
        return via_cache[point_key]

    source = key(start[0], start[1], LAYERS.index(start[2]))
    target = key(goal[0], goal[1], LAYERS.index(goal[2]))
    # Keep the final unchecked snap-to-pad segment very short.  The former
    # 0.8 mm acceptance radius could jump across adjacent fine-pitch copper.
    target_radius = math.ceil(0.12 / step)
    target_candidates = {
        (target[0] + dx, target[1] + dy, target[2])
        for dx in range(-target_radius, target_radius + 1)
        for dy in range(-target_radius, target_radius + 1)
        if dx * dx + dy * dy <= target_radius * target_radius
        if track_safe((target[0] + dx, target[1] + dy, target[2]))
    }
    if not target_candidates:
        target_candidates = {target}
    queue = [(0.0, source)]
    distance = {source: 0.0}
    parent = {}
    moves = ((1, 0), (0, 1), (-1, 0), (0, -1),
             (1, 1), (-1, 1), (-1, -1), (1, -1))
    visited = 0
    reached_target = None

    while queue:
        _, current = heapq.heappop(queue)
        visited += 1
        if visited > MAX_VISITED:
            raise RuntimeError(
                f"No route found for {net}: search limit {MAX_VISITED} states"
            )
        if current in target_candidates:
            reached_target = current
            break

        for dx, dy in moves:
            candidate = (current[0] + dx, current[1] + dy, current[2])
            if not (0 <= candidate[0] <= nx and 0 <= candidate[1] <= ny):
                continue
            if not track_safe(candidate):
                continue
            cost = distance[current] + (math.sqrt(2) if dx and dy else 1.0)
            if cost < distance.get(candidate, math.inf):
                distance[candidate] = cost
                parent[candidate] = current
                heuristic = math.hypot(candidate[0] - target[0],
                                       candidate[1] - target[1])
                heapq.heappush(queue, (cost + heuristic, candidate))

        if via_safe(current):
            for layer_index in range(len(LAYERS)):
                if layer_index == current[2]:
                    continue
                candidate = (current[0], current[1], layer_index)
                cost = distance[current] + VIA_TRANSITION_COST
                if cost < distance.get(candidate, math.inf):
                    distance[candidate] = cost
                    parent[candidate] = current
                    heuristic = math.hypot(candidate[0] - target[0],
                                           candidate[1] - target[1])
                    heapq.heappush(queue, (cost + heuristic, candidate))

    if reached_target is None:
        reached = [
            (LAYERS[state[2]],) + xy(state)
            for state in distance
        ]
        extents = {
            board.GetLayerName(layer): (
                min((x for candidate, x, _ in reached if candidate == layer),
                    default=float("nan")),
                max((x for candidate, x, _ in reached if candidate == layer),
                    default=float("nan")),
                min((y for candidate, _, y in reached if candidate == layer),
                    default=float("nan")),
                max((y for candidate, _, y in reached if candidate == layer),
                    default=float("nan")),
            )
            for layer in LAYERS
        }
        nearest = sorted(
            (
                (math.hypot(state[0] - target[0],
                            state[1] - target[1]) * step,
                 board.GetLayerName(LAYERS[state[2]]),
                 *xy(state))
                for state in distance
            ),
            key=lambda item: item[0],
        )[:8]
        raise RuntimeError(
            f"No route found for {net} after {visited} states; "
            f"reachable extents {extents}; nearest {nearest}"
        )

    states = [reached_target]
    while states[-1] != source:
        states.append(parent[states[-1]])
    states.reverse()
    points = [(xy(state)[0], xy(state)[1], state[2]) for state in states]
    points[0] = (start[0], start[1], points[0][2])
    points[-1] = (goal[0], goal[1], points[-1][2])

    chains = []
    chain = [points[0]]
    transitions = []
    for previous, current in zip(points, points[1:]):
        if current[2] != previous[2]:
            chains.append(chain)
            transitions.append(current[:2])
            chain = [current]
        else:
            chain.append(current)
    chains.append(chain)

    for chain in chains:
        for a, b in zip(simplify(chain), simplify(chain)[1:]):
            add_track(board, net, LAYERS[chain[0][2]], a[:2], b[:2])
    for point in dict.fromkeys(transitions):
        add_via(board, net, point)

    print(
        f"Routed {net}: {visited} states, "
        f"{len(dict.fromkeys(transitions))} transition vias"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", nargs="?", type=Path,
                        default=Path("boards/HAT/layout/layout.kicad_pcb"))
    parser.add_argument("nets", nargs="*", choices=tuple(ROUTES))
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    for net in (args.nets or list(ROUTES)):
        if net == "CODEC4.CODEC4_VREF":
            pad = next(
                pad for pad in board.FindFootprintByReference("C68").Pads()
                if pad.GetNumber() == "1"
            )
            position = pad.GetPosition()
            point = (pcbnew.ToMM(position.x), pcbnew.ToMM(position.y))
            print(f"Staged {net}: transition through C68 pad 1 at {point}")
            route(
                board, net,
                (138.93, 82.95, pcbnew.F_Cu),
                (point[0], point[1], pcbnew.In2_Cu),
            )
        elif net in BRANCHED_ROUTES:
            for start, goal in BRANCHED_ROUTES[net]:
                route(board, net, start, goal)
        elif net in STAGED_ROUTES:
            for start, goal in zip(STAGED_ROUTES[net], STAGED_ROUTES[net][1:]):
                if start[:2] == goal[:2] and start[2] != goal[2]:
                    add_via(board, net, start[:2])
                    print(f"Staged {net}: transition via at {start[:2]}")
                else:
                    route(board, net, start, goal)
        else:
            route(board, net, *ROUTES[net])
        pcbnew.SaveBoard(str(args.board), board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(args.board), board)


if __name__ == "__main__":
    main()
