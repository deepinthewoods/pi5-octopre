#!/usr/bin/env python3
"""Trial the C84 ground stitch with a coordinated wiper detour."""

from pathlib import Path
import math

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def p(value):
    return pcbnew.VECTOR2I_MM(*value)


def segment_key(start, end):
    return frozenset(((p(start).x, p(start).y), (p(end).x, p(end).y)))


segments = (
    ("CTRL_WIPER_04", pcbnew.In2_Cu,
     (143.23, 78.53), (139.93, 81.78), +1, 0.55),
    ("CTRL_WIPER_06", pcbnew.In2_Cu,
     (143.30, 78.87), (137.90, 84.22), +1, 0.55),
    ("CTRL_WIPER_07", pcbnew.B_Cu,
     (141.05, 81.01), (136.80, 85.21), +1, 0.55),
)
wanted = {(net, layer, segment_key(start, end))
          for net, layer, start, end, _, _ in segments}
removed = set()
for item in list(board.GetTracks()):
    if isinstance(item, pcbnew.PCB_VIA):
        continue
    candidate = (
        item.GetNetname(), item.GetLayer(),
        frozenset(((item.GetStart().x, item.GetStart().y),
                   (item.GetEnd().x, item.GetEnd().y))),
    )
    if candidate in wanted:
        board.Delete(item)
        removed.add(candidate)
if removed != wanted:
    raise RuntimeError(f"expected three C84 crossing segments, found {len(removed)}")

via = pcbnew.PCB_VIA(board)
via.SetPosition(p((140.50, 81.55)))
via.SetWidth(pcbnew.FromMM(0.35))
via.SetDrill(pcbnew.FromMM(0.15))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(board.FindNet("GND"))
board.Add(via)


def add_track(net, layer, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(p(start))
    track.SetEnd(p(end))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net))
    board.Add(track)


def bowed(net, layer, start, end, sign, offset):
    q = (140.50, 81.55)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    projection = ((q[0] - start[0]) * ux + (q[1] - start[1]) * uy)
    before_d = max(0.0, projection - 0.90)
    after_d = min(length, projection + 0.90)
    before = (start[0] + ux * before_d, start[1] + uy * before_d)
    after = (start[0] + ux * after_d, start[1] + uy * after_d)
    centre = (start[0] + ux * projection, start[1] + uy * projection)
    waypoint = (centre[0] - sign * uy * offset,
                centre[1] + sign * ux * offset)
    points = (start, before, waypoint, after, end)
    for first, second in zip(points, points[1:]):
        add_track(net, layer, first, second)


for net, layer, start, end, sign, offset in segments:
    bowed(net, layer, start, end, sign, offset)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added trial C84 ground stitch and coordinated wiper detour")
