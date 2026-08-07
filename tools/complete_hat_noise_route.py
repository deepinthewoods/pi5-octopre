#!/usr/bin/env python3
"""Finish the two local connections Freerouting cannot close on the R4 HAT.

This also pulls the controller-wiper escape away from the lower board edge and
moves the paired fiducials into their reserved copper-free location. Run after
import_freerouting_session.py and finish_hat.py.
"""

from pathlib import Path

import pcbnew

from route_hat_remaining import route


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add_track(net_name, layer, start, end, width):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(point(*start))
    track.SetEnd(point(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


# Freerouting uses the full 0.22 mm strip left at the lower edge. Remove only
# that short section and let the clearance-aware local router find a legal path
# across the four available signal layers.
removed = 0
for item in list(board.GetTracks()):
    start = item.GetStart() if not isinstance(item, pcbnew.PCB_VIA) else None
    end = item.GetEnd() if not isinstance(item, pcbnew.PCB_VIA) else None
    sx = pcbnew.ToMM(start.x) if start else 0.0
    sy = pcbnew.ToMM(start.y) if start else 0.0
    ex = pcbnew.ToMM(end.x) if end else 0.0
    ey = pcbnew.ToMM(end.y) if end else 0.0
    is_retry_via = (
        isinstance(item, pcbnew.PCB_VIA)
        and item.GetPosition() != point(135.725, 97.958)
        and pcbnew.ToMM(item.GetPosition().y) > 95.0
    )
    is_retry_track = (
        not isinstance(item, pcbnew.PCB_VIA)
        and (item.GetLayer() == pcbnew.In3_Cu
             or (item.GetLayer() == pcbnew.B_Cu
                 and min(sx, ex) >= 136.4 and min(sy, ey) >= 95.7)
             or (item.GetLayer() == pcbnew.In2_Cu
                 and ((135.70 <= sx <= 136.50
                       and 135.70 <= ex <= 136.50 and sy > 97.8 and ey > 97.8)
                      or (150.90 <= sx <= 151.50
                          and 150.90 <= ex <= 151.50
                          and sy > 95.6 and ey > 95.6))))
    )
    is_edge_track = (
        not isinstance(item, pcbnew.PCB_VIA)
        and item.GetLayer() == pcbnew.In2_Cu
        and (max(sy, ey) > 99.5
             or abs(sy - 99.4) < 0.001
             or abs(ey - 99.4) < 0.001)
    )
    if (item.GetNetname() == "CTRL_WIPER_16"
            and (is_retry_via or is_retry_track or is_edge_track)):
        board.Delete(item)
        removed += 1
if removed == 0:
    raise RuntimeError("no lower-edge CTRL_WIPER_16 route found")
route(board, "CTRL_WIPER_16",
      (135.725, 97.958, pcbnew.In2_Cu),
      (151.2565, 95.7851, pcbnew.In2_Cu), pad=8.0, step=0.025)

# J_CONTROLS pins 1 and 2 intentionally share CONTROL_3V3. A direct top-layer
# link is shorter and more robust than asking the router to escape both PTHs.
if not any(not isinstance(item, pcbnew.PCB_VIA)
           and item.GetNetname() == "CONTROL_3V3"
           and item.GetLayer() == pcbnew.F_Cu
           and item.GetStart() == point(160.5, 66.0)
           and item.GetEnd() == point(163.04, 66.0)
           for item in board.GetTracks()):
    add_track("CONTROL_3V3", pcbnew.F_Cu,
              (160.5, 66.0), (163.04, 66.0), 0.30)

# Paired top/bottom fiducials share a copper-free optical target location.
for reference in ("FID1", "FID3"):
    board.FindFootprintByReference(reference).SetPosition(point(143.0, 59.0))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Completed HAT local routes and moved paired fiducials")
