#!/usr/bin/env python3
"""Export selected LONG_2L nets against immutable completed copper."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "long_2l_local_all.dsn"
TARGETS = set(sys.argv[1:])
if not TARGETS:
    raise SystemExit("usage: prepare_long_2l_local_route.py NET [NET ...]")

board = pcbnew.LoadBoard(str(BOARD_PATH))
for zone in list(board.Zones()):
    board.Delete(zone)

local = pcbnew.NETCLASS("FineLocal")
local.SetClearance(pcbnew.FromMM(0.10))
local.SetTrackWidth(pcbnew.FromMM(0.10))
local.SetViaDiameter(pcbnew.FromMM(0.60))
local.SetViaDrill(pcbnew.FromMM(0.30))
board.GetNetClasses()["FineLocal"] = local
settings = board.GetDesignSettings().m_NetSettings
for name in TARGETS:
    if board.FindNet(name) is None:
        raise SystemExit(f"unknown net: {name}")
    settings.SetNetclassPatternAssignment(name, "FineLocal")


def polygon_set(points):
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in points:
        chain.Append(pcbnew.VECTOR2I_MM(x, y))
    chain.SetClosed(True)
    result = pcbnew.SHAPE_POLY_SET()
    result.AddOutline(chain)
    return result


keepouts = {
    pcbnew.F_Cu: pcbnew.SHAPE_POLY_SET(),
    pcbnew.B_Cu: pcbnew.SHAPE_POLY_SET(),
}


def merge(layer, points):
    keepouts[layer].BooleanAdd(polygon_set(points))


for item in list(board.GetTracks()):
    if item.GetNetname() in TARGETS:
        board.Delete(item)
        continue
    if isinstance(item, pcbnew.PCB_VIA):
        position = item.GetPosition()
        x, y = pcbnew.ToMM(position.x), pcbnew.ToMM(position.y)
        radius = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + 0.10
        outline = (
            (x - radius, y - radius), (x + radius, y - radius),
            (x + radius, y + radius), (x - radius, y + radius),
        )
        merge(pcbnew.F_Cu, outline)
        merge(pcbnew.B_Cu, outline)
    else:
        start, end = item.GetStart(), item.GetEnd()
        x0, y0 = pcbnew.ToMM(start.x), pcbnew.ToMM(start.y)
        x1, y1 = pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length > 1e-9:
            radius = pcbnew.ToMM(item.GetWidth()) / 2 + 0.10
            ux, uy = dx / length, dy / length
            px, py = -uy * radius, ux * radius
            merge(item.GetLayer(), (
                (x0 - ux * radius + px, y0 - uy * radius + py),
                (x1 + ux * radius + px, y1 + uy * radius + py),
                (x1 + ux * radius - px, y1 + uy * radius - py),
                (x0 - ux * radius - px, y0 - uy * radius - py),
            ))
    board.Delete(item)


def add_keepout(layer, chain, index):
    zone = pcbnew.ZONE(board)
    zone.SetZoneName(f"COMPLETED_COPPER_{layer}_{index}")
    zone.SetIsRuleArea(True)
    zone.SetLayer(layer)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    zone.SetDoNotAllowCopperPour(False)
    outline = zone.Outline()
    outline.NewOutline()
    for point_index in range(chain.PointCount()):
        p = chain.CPoint(point_index)
        outline.Append(p.x, p.y)
    board.Add(zone)


for layer, shapes in keepouts.items():
    shapes.Simplify()
    for index in range(shapes.OutlineCount()):
        add_keepout(layer, shapes.Outline(index), index + 1)

if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export local-route DSN")
print(f"Exported {DSN_PATH.relative_to(ROOT)} for {sorted(TARGETS)}")
