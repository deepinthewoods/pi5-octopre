#!/usr/bin/env python3
"""Export a tiny DSN for the three remaining integrated-board connections.

Completed copper becomes merged routing keepout geometry instead of thousands
of protected Specctra wires.  This gives Freerouting a small, stable problem
while preserving every already-verified route on the real KiCad board.
"""

from pathlib import Path
import math
import re
import sys
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "integrated_2l_local.dsn"
DEFAULT_TARGETS = {
    # KiCad's post-import connectivity audit finds these session joins open;
    # route each affected net afresh against immutable completed copper.
    "U1_IN2_P",
    "CODEC1_I2C_SCL",
    "CODEC2.CODEC2_RIN2_FILTERED",
    "ADC_SD2_CODEC",
}
TARGETS = set(sys.argv[1:]) or DEFAULT_TARGETS

board = pcbnew.LoadBoard(str(BOARD_PATH))
for zone in list(board.Zones()):
    board.Delete(zone)

# The ordinary local-signal class is 0.10/0.10 mm.  A dedicated GND pass uses
# wider copper and standard 0.25 mm mechanical drills.
class_name = "GroundRoute" if TARGETS == {"GND"} else "FineLocal"
local = pcbnew.NETCLASS(class_name)
local.SetClearance(pcbnew.FromMM(0.12 if class_name == "GroundRoute" else 0.10))
local.SetTrackWidth(pcbnew.FromMM(0.20 if class_name == "GroundRoute" else 0.10))
local.SetViaDiameter(pcbnew.FromMM(0.55 if class_name == "GroundRoute" else 0.45))
local.SetViaDrill(pcbnew.FromMM(0.25 if class_name == "GroundRoute" else 0.20))
board.GetNetClasses()[class_name] = local
settings = board.GetDesignSettings().m_NetSettings
for name in TARGETS:
    settings.SetNetclassPatternAssignment(name, class_name)
obstacle_margin = 0.12 if TARGETS == {"GND"} else 0.10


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
        p = item.GetPosition()
        x, y = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        radius = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + obstacle_margin
        shape = (
            (x - radius, y - radius), (x + radius, y - radius),
            (x + radius, y + radius), (x - radius, y + radius),
        )
        merge(pcbnew.F_Cu, shape)
        merge(pcbnew.B_Cu, shape)
    else:
        start, end = item.GetStart(), item.GetEnd()
        x0, y0 = pcbnew.ToMM(start.x), pcbnew.ToMM(start.y)
        x1, y1 = pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length > 1e-9:
            radius = pcbnew.ToMM(item.GetWidth()) / 2 + obstacle_margin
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
        point = chain.CPoint(point_index)
        outline.Append(point.x, point.y)
    board.Add(zone)


for layer, shapes in keepouts.items():
    shapes.Simplify()
    for index in range(shapes.OutlineCount()):
        add_keepout(layer, shapes.Outline(index), index + 1)

if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export local-route DSN")

text = DSN_PATH.read_text()
remove_nets = {
    net.GetNetname() for net in board.GetNetsByNetcode().values()
    if net.GetNetCode() != 0 and net.GetNetname() not in TARGETS
}
for name in sorted(remove_nets, key=len, reverse=True):
    pattern = rf"\n    \(net {re.escape(name)}\n      \(pins [^)]*\)\n    \)"
    text, count = re.subn(pattern, "", text)
    if count != 1:
        raise RuntimeError(f"expected one DSN network entry for {name}, found {count}")
    text = re.sub(rf"(?<!\S){re.escape(name)}(?!\S)", "", text)
DSN_PATH.write_text(text)

print(
    f"Exported {DSN_PATH.relative_to(ROOT)} with {len(TARGETS)} target nets "
    f"and {sum(shape.OutlineCount() for shape in keepouts.values())} "
    "merged copper obstacles"
)
