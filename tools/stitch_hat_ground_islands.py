#!/usr/bin/env python3
"""Tie accessible surface-ground islands into the HAT's solid In1 plane."""

from pathlib import Path
import math

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")

outline = pcbnew.SHAPE_POLY_SET()
board.GetBoardPolygonOutlines(outline)
edges = [item for item in board.GetDrawings()
         if item.GetLayer() == pcbnew.Edge_Cuts]
keepouts = [zone for zone in board.Zones() if zone.GetIsRuleArea()]
obstacles = [
    item for item in board.GetTracks()
    if item.GetNetname() != "GND"
] + [
    pad for footprint in board.GetFootprints() for pad in footprint.Pads()
    if pad.GetNetname() != "GND"
] + keepouts
existing_vias = [item for item in board.GetTracks()
                 if isinstance(item, pcbnew.PCB_VIA)]


def through_ground_points():
    result = [item.GetPosition() for item in existing_vias
              if item.GetNetname() == "GND"]
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if (pad.GetNetname() == "GND"
                    and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH):
                result.append(pad.GetPosition())
    return result


def safe(point):
    if not outline.Contains(point):
        return False
    if any(edge.HitTest(point, pcbnew.FromMM(0.50)) for edge in edges):
        return False
    if any(via.HitTest(point, pcbnew.FromMM(0.28)) for via in existing_vias):
        return False
    for item in obstacles:
        if isinstance(item, pcbnew.ZONE):
            if (item.Outline().Contains(point)
                    or item.HitTest(point, pcbnew.FromMM(0.28))):
                return False
        elif item.HitTest(point, pcbnew.FromMM(0.28)):
            return False
    return True


def candidate(chain):
    box = chain.BBox()
    x0 = math.ceil(pcbnew.ToMM(box.GetLeft()) * 10) / 10
    x1 = math.floor(pcbnew.ToMM(box.GetRight()) * 10) / 10
    y0 = math.ceil(pcbnew.ToMM(box.GetTop()) * 10) / 10
    y1 = math.floor(pcbnew.ToMM(box.GetBottom()) * 10) / 10
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    points = []
    y = y0
    while y <= y1 + 1e-9:
        x = x0
        while x <= x1 + 1e-9:
            points.append((x, y))
            x += 0.10
        y += 0.10
    # Prefer the middle of each island, where copper overlap is most robust.
    points.sort(key=lambda value: math.hypot(value[0] - cx, value[1] - cy))
    for value in points:
        point = pcbnew.VECTOR2I_MM(*value)
        if chain.PointInside(point) and safe(point):
            return value
    return None


added = []
through = through_ground_points()
for zone in board.Zones():
    if zone.GetZoneName() not in {"GND_TOP", "GND_BOTTOM"}:
        continue
    polygons = zone.GetFilledPolysList(zone.GetFirstLayer())
    for index in range(polygons.OutlineCount()):
        chain = polygons.Outline(index)
        if any(chain.PointInside(point) for point in through):
            continue
        position = candidate(chain)
        if position is None:
            continue
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(*position))
        via.SetWidth(pcbnew.FromMM(0.35))
        via.SetDrill(pcbnew.FromMM(0.15))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(gnd)
        board.Add(via)
        existing_vias.append(via)
        through.append(via.GetPosition())
        added.append((zone.GetZoneName(), index, position))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
for name, index, position in added:
    print(f"Stitched {name} island {index} at {position[0]:.2f}, {position[1]:.2f}")
print(f"Added {len(added)} HAT ground-island stitching vias")
