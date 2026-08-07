#!/usr/bin/env python3
"""Replace two autorouter edge spines with explicit layer-separated lanes."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def point_key(point):
    return (point.x, point.y)


def remove_tracks(net_name, layer, segments):
    wanted = {
        frozenset((point_key(pcbnew.VECTOR2I_MM(*start)),
                   point_key(pcbnew.VECTOR2I_MM(*end))))
        for start, end in segments
    }
    removed = set()
    for item in list(board.GetTracks()):
        if (isinstance(item, pcbnew.PCB_VIA)
                or item.GetNetname() != net_name
                or item.GetLayer() != layer):
            continue
        key = frozenset((point_key(item.GetStart()), point_key(item.GetEnd())))
        if key in wanted:
            board.Delete(item)
            removed.add(key)
    if removed != wanted:
        raise RuntimeError(
            f"expected {len(wanted)} {net_name} edge segments, "
            f"removed {len(removed)}"
        )


def add_track(net_name, layer, start, end, width):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def add_via(net_name, position, diameter=0.60, drill=0.30):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


remove_tracks(
    "CODEC1_I2C_SCL", pcbnew.F_Cu,
    (
        ((157.0, 97.5), (156.3383, 97.5)),
        ((156.3383, 97.5), (154.0184, 99.8199)),
        ((154.0184, 99.8199), (126.0961, 99.8199)),
        ((126.0961, 99.8199), (124.7107, 98.4345)),
    ),
)
add_track("CODEC1_I2C_SCL", pcbnew.F_Cu,
          (124.7107, 98.4345), (127.60, 94.60), 0.12)
add_via("CODEC1_I2C_SCL", (127.60, 94.60))
add_track("CODEC1_I2C_SCL", pcbnew.In2_Cu,
          (127.60, 94.60), (156.00, 94.60), 0.12)
add_via("CODEC1_I2C_SCL", (156.00, 94.60))
add_track("CODEC1_I2C_SCL", pcbnew.F_Cu,
          (156.00, 94.60), (157.00, 97.50), 0.12)

remove_tracks(
    "PI_3V3", pcbnew.B_Cu,
    (
        ((108.0, 98.0), (109.0117, 98.0)),
        ((109.0117, 98.0), (110.7908, 99.7791)),
        ((110.7908, 99.7791), (147.5498, 99.7791)),
        ((147.5498, 99.7791), (148.6385, 98.6904)),
    ),
)
add_track("PI_3V3", pcbnew.B_Cu,
          (108.00, 95.8289), (108.50, 95.30), 0.30)
add_via("PI_3V3", (108.50, 95.30), 0.70, 0.35)
add_track("PI_3V3", pcbnew.In2_Cu,
          (108.50, 95.30), (149.00, 95.30), 0.30)
add_via("PI_3V3", (149.00, 95.30), 0.70, 0.35)
add_track("PI_3V3", pcbnew.B_Cu,
          (149.00, 95.30), (148.6385, 98.6904), 0.30)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Rerouted HAT lower-edge I2C and 3V3 spines on explicit inner lanes")
