#!/usr/bin/env python3
"""Add reviewed escape routes for the final LONG_2L congestion points.

Every route group is checkpointed and checked with KiCad DRC by the calling
workflow.  Coordinates are deliberately explicit so the manufacturing source
records the reviewed geometry rather than relying on an opaque router result.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add_track(board, net, layer, a, b, width):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(point(*a))
    track.SetEnd(point(*b))
    track.SetLayer(layer)
    track.SetWidth(pcbnew.FromMM(width))
    track.SetNet(net)
    board.Add(track)


def add_via(board, net, at):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point(*at))
    via.SetWidth(pcbnew.FromMM(0.60))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)


def add_path(board, netname, width, nodes):
    """Nodes are (x, y, layer); a layer change inserts a through via."""
    net = board.FindNet(netname)
    if net is None:
        raise ValueError(f"unknown net {netname}")
    for first, second in zip(nodes, nodes[1:]):
        a, b = first[:2], second[:2]
        layer_a, layer_b = first[2], second[2]
        if layer_a != layer_b:
            if a != b:
                raise ValueError("layer changes must use duplicate coordinates")
            add_via(board, net, a)
        else:
            add_track(board, net, layer_a, a, b, width)


ROUTES = {
    "lrck_u6_pad_escape": [
        ("LRCK", 0.10, [
            (230.8500, 124.0700, pcbnew.B_Cu),
            (231.4000, 123.5200, pcbnew.B_Cu),
            (231.4000, 122.6000, pcbnew.B_Cu),
        ]),
    ],
    "bclk_u6_manual": [
        ("BCLK", 0.10, [
            (229.9500, 122.8500, pcbnew.B_Cu),
            (229.9500, 122.8500, pcbnew.F_Cu),
            (229.9500, 124.7500, pcbnew.F_Cu),
            (240.5000, 124.7500, pcbnew.F_Cu),
            (240.5000, 124.7500, pcbnew.B_Cu),
        ]),
    ],
    "bclk_codec_escapes": [
        ("BCLK", 0.10, [
            (229.9500, 124.0700, pcbnew.B_Cu),
            (229.9500, 122.8500, pcbnew.B_Cu),
        ]),
        ("BCLK", 0.10, [
            (229.9500, 146.5700, pcbnew.B_Cu),
            (229.9500, 145.3500, pcbnew.B_Cu),
        ]),
    ],
    "lrck_u6_escape": [
        ("LRCK", 0.10, [
            (230.8500, 124.0700, pcbnew.B_Cu),
            (230.8500, 122.8500, pcbnew.B_Cu),
            (232.0000, 122.8500, pcbnew.B_Cu),
            (232.0000, 115.5000, pcbnew.B_Cu),
            (216.7500, 115.5000, pcbnew.B_Cu),
            (216.7500, 119.7500, pcbnew.B_Cu),
            (218.3750, 119.7500, pcbnew.B_Cu),
        ]),
    ],
    "control_u11_supply": [
        ("CONTROL_3V3", 0.10, [
            (263.8625, 128.2750, pcbnew.B_Cu),
            (265.2500, 128.2750, pcbnew.B_Cu),
            (265.2500, 125.5000, pcbnew.B_Cu),
            (262.7500, 125.5000, pcbnew.B_Cu),
        ]),
    ],
    "codec_u5_supply": [
        ("CODEC_3V3_D", 0.10, [
            (205.875, 136.000, pcbnew.F_Cu),
            (208.750, 133.125, pcbnew.F_Cu),
            (208.750, 121.750, pcbnew.F_Cu),
            (207.250, 121.750, pcbnew.F_Cu),
            (207.250, 122.750, pcbnew.F_Cu),
            (207.250, 122.750, pcbnew.B_Cu),
            (206.600, 124.070, pcbnew.B_Cu),
        ]),
    ],
    "i2c_scl_190": [
        ("I2C_ROOT_SCL", 0.10, [
            (255.50, 140.425, pcbnew.B_Cu),
            (255.50, 141.75, pcbnew.B_Cu),
            (255.50, 141.75, pcbnew.F_Cu),
            (260.00, 148.27, pcbnew.F_Cu),
            (260.00, 148.27, pcbnew.B_Cu),
            (258.02, 148.27, pcbnew.B_Cu),
        ]),
        ("I2C_ROOT_SCL", 0.10, [
            (260.00, 148.27, pcbnew.F_Cu),
            (278.80, 151.55, pcbnew.F_Cu),
            (278.80, 151.55, pcbnew.B_Cu),
            (280.80, 151.55, pcbnew.B_Cu),
        ]),
    ],
    "mclk": [
        ("MCLK_CODEC2", 0.15, [
            (228.15, 124.07, pcbnew.B_Cu),
            (228.15, 121.00, pcbnew.B_Cu),
            (228.15, 121.00, pcbnew.F_Cu),
            (234.50, 110.50, pcbnew.F_Cu),
            (237.27, 110.50, pcbnew.F_Cu),
            (237.27, 110.50, pcbnew.B_Cu),
            (237.27, 111.675, pcbnew.B_Cu),
        ]),
    ],
    "codec_i2c": [
        ("CODEC3_I2C_SCL", 0.15, [
            (272.98, 144.37, pcbnew.B_Cu),
            (270.50, 144.37, pcbnew.B_Cu),
            (270.50, 144.37, pcbnew.F_Cu),
            (270.00, 149.50, pcbnew.F_Cu),
            (270.00, 149.50, pcbnew.B_Cu),
            (270.625, 149.50, pcbnew.B_Cu),
        ]),
    ],
    "pi5v": [
        ("PI_5V", 0.50, [
            (280.390896, 109.90, pcbnew.B_Cu),
            (278.50, 109.90, pcbnew.B_Cu),
            (278.50, 109.90, pcbnew.F_Cu),
            (278.50, 107.50, pcbnew.F_Cu),
            (307.00, 107.50, pcbnew.F_Cu),
            (307.00, 152.50, pcbnew.F_Cu),
            (308.60, 152.50, pcbnew.F_Cu),
            (308.60, 152.50, pcbnew.B_Cu),
            (308.60, 154.09, pcbnew.B_Cu),
        ]),
    ],
}


parser = argparse.ArgumentParser()
parser.add_argument("group", choices=sorted(ROUTES))
args = parser.parse_args()

board = pcbnew.LoadBoard(str(BOARD_PATH))
for route in ROUTES[args.group]:
    add_path(board, *route)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added reviewed route group: {args.group}")
