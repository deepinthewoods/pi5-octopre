#!/usr/bin/env python3
"""Prototype one reviewed dense HAT gap route before making it permanent."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))

via_point = pcbnew.VECTOR2I_MM(136.5500, 84.4300)
if not any(
    isinstance(item, pcbnew.PCB_VIA)
    and item.GetNetname() == "CODEC_3V3_A"
    and item.GetPosition() == via_point
    for item in board.GetTracks()
):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(via_point)
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet("CODEC_3V3_A"))
    board.Add(via)

old_segments = (
    ((140.1200, 80.5900), (136.2200, 84.4900)),
    ((140.1200, 80.5900), (137.0000, 83.7100)),
    ((137.0000, 83.7100), (135.8000, 83.8000)),
    ((135.8000, 83.8000), (135.8000, 84.4900)),
    ((135.8000, 84.4900), (136.2200, 84.4900)),
    ((136.2200, 84.4900), (133.8200, 84.5400)),
    ((133.8200, 84.5400), (133.1200, 85.1900)),
    ((133.1200, 85.1900), (133.1200, 86.0900)),
    ((133.1200, 86.0900), (132.9200, 86.3900)),
    ((132.9200, 86.3900), (132.7200, 86.4900)),
    ((132.7200, 86.4900), (131.9700, 86.5400)),
    ((131.9700, 86.5400), (130.6200, 87.1900)),
    ((130.6200, 87.1900), (130.3200, 87.1900)),
    ((130.3200, 87.1900), (130.0700, 87.4400)),
    ((130.0700, 87.4400), (129.2700, 87.8000)),
    ((129.2700, 87.8000), (129.0200, 87.6500)),
)
wanted = {
    frozenset(((pcbnew.VECTOR2I_MM(*start).x,
                pcbnew.VECTOR2I_MM(*start).y),
               (pcbnew.VECTOR2I_MM(*end).x,
                pcbnew.VECTOR2I_MM(*end).y)))
    for start, end in old_segments
}
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != "CTRL_WIPER_01"
            or item.GetLayer() != pcbnew.B_Cu):
        continue
    key = frozenset(((item.GetStart().x, item.GetStart().y),
                     (item.GetEnd().x, item.GetEnd().y)))
    if key in wanted:
        board.Delete(item)

power_start = pcbnew.VECTOR2I_MM(136.5500, 84.4300)
power_end = pcbnew.VECTOR2I_MM(135.1465, 84.1035)
if not any(
    not isinstance(item, pcbnew.PCB_VIA)
    and item.GetNetname() == "CODEC_3V3_A"
    and item.GetLayer() == pcbnew.B_Cu
    and {(item.GetStart().x, item.GetStart().y),
         (item.GetEnd().x, item.GetEnd().y)}
    == {(power_start.x, power_start.y), (power_end.x, power_end.y)}
    for item in board.GetTracks()
):
    power_track = pcbnew.PCB_TRACK(board)
    power_track.SetStart(power_start)
    power_track.SetEnd(power_end)
    power_track.SetWidth(pcbnew.FromMM(0.12))
    power_track.SetLayer(pcbnew.B_Cu)
    power_track.SetNet(board.FindNet("CODEC_3V3_A"))
    board.Add(power_track)


def collinear_only(points, tolerance=0.0):
    result = [points[0]]
    for point in points[1:]:
        if len(result) > 1:
            a, b = result[-2], result[-1]
            cross = ((b[0] - a[0]) * (point[1] - b[1])
                     - (b[1] - a[1]) * (point[0] - b[0]))
            if abs(cross) < 1e-9:
                result[-1] = point
                continue
        result.append(point)
    return result


local_router.LAYERS = (pcbnew.F_Cu,)
local_router.TRACK_WIDTH = 0.12
local_router.TRACK_CLEARANCE_MARGIN = 0.18
local_router.simplify = collinear_only
local_router.route(
    board, "CTRL_WIPER_01",
    (140.1200, 80.5900, pcbnew.F_Cu),
    (129.0200, 87.6500, pcbnew.F_Cu),
    pad=5.0, step=0.025,
)


pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added trial U4 AVDD In2 route")
