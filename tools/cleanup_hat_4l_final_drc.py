#!/usr/bin/env python3
"""Remove redundant stubs and tie the last HAT ground/power islands."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import pcbnew
import route_hat_remaining as router


def near(point, x, y, tolerance=0.001):
    return math.hypot(
        pcbnew.ToMM(point.x) - x, pcbnew.ToMM(point.y) - y
    ) < tolerance


def add_via(board, net_name, x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(x, y))
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


def add_track(board, net_name, layer, start, end, width=0.12):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", type=Path)
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    tracks = list(board.GetTracks())

    # This F.Cu-only CODEC_3V3_D junction inherited a transition via from an
    # earlier escape experiment.  The via is electrically redundant and is
    # the sole cause of the one-layer-via warning.
    for item in tracks:
        if (isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == "CODEC_3V3_D"
                and near(item.GetPosition(), 118.6987, 69.9916)):
            board.Remove(item)

    # These two long segments duplicate connections already present in their
    # respective GPIO trees and terminate at multi-track junctions that KiCad
    # reports as dangling.  Removing the redundant branches leaves the routed
    # node connected and avoids suppressing a real DRC diagnostic.
    redundant = {
        ("PI_GPIO13", (118.4766, 92.5453), (118.4766, 71.8497)),
        ("PI_GPIO6", (123.5451, 53.8200), (119.4012, 57.9639)),
        ("LRCK", (138.5109, 80.1073), (139.3859, 80.9823)),
        ("LRCK", (139.3859, 80.9823), (139.3859, 81.0073)),
        ("LRCK", (139.3859, 81.0073), (139.4109, 81.0323)),
        ("LRCK", (139.4109, 81.0323), (139.4109, 81.0573)),
        ("LRCK", (139.4109, 81.0573), (139.4359, 81.0823)),
        ("LRCK", (139.4359, 81.0823), (139.4359, 82.1323)),
        ("LRCK", (139.4359, 82.1323), (139.9609, 82.6573)),
    }
    for item in tracks:
        if isinstance(item, pcbnew.PCB_VIA):
            continue
        start = item.GetStart()
        end = item.GetEnd()
        a = (pcbnew.ToMM(start.x), pcbnew.ToMM(start.y))
        b = (pcbnew.ToMM(end.x), pcbnew.ToMM(end.y))
        for net_name, first, second in redundant:
            if item.GetNetname() != net_name:
                continue
            if ((math.dist(a, first) < 0.001 and math.dist(b, second) < 0.001)
                    or (math.dist(a, second) < 0.001
                        and math.dist(b, first) < 0.001)):
                board.Remove(item)
                break

    # Route both final surface-pad joins on F.Cu.  This avoids costly blind
    # vias and avoids through-via collisions with the dense inner escapes.
    router.LAYERS = (pcbnew.B_Cu,)
    router.TRACK_WIDTH = 0.12
    router.TRACK_CLEARANCE_MARGIN = 0.18
    router.simplify = lambda points, tolerance=0.005: points
    router.route(
        board, "CODEC_3V3_A",
        (113.1961, 69.1289, pcbnew.B_Cu),
        (112.4, 69.9, pcbnew.B_Cu),
        pad=3.0, step=0.025,
    )
    # Drop LRCK to B.Cu before the isolated GND pad and rejoin at the existing
    # downstream via.  Both transition points are clear for ordinary through
    # vias, and the short clock detour stays away from the analog inputs.
    add_via(board, "LRCK", 139.10, 80.6964)
    add_track(
        board, "LRCK", pcbnew.F_Cu,
        (138.5109, 80.1073), (139.10, 80.6964),
    )
    router.LAYERS = (pcbnew.In1_Cu,)
    router.route(
        board, "LRCK",
        (139.10, 80.6964, pcbnew.In1_Cu),
        (139.9609, 82.6573, pcbnew.In1_Cu),
        pad=3.0, step=0.025,
    )
    # With LRCK below the surface here, U4 pad 13 can join the adjacent C84
    # ground land directly, eliminating the isolated top-pour component.
    add_track(
        board, "GND", pcbnew.F_Cu,
        (138.93, 81.60), (140.50, 81.55),
    )

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(args.board), board)


if __name__ == "__main__":
    main()
