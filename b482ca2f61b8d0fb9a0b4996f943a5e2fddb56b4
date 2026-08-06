#!/usr/bin/env python3
"""Shift U1's bottom decoupler 0.30 mm to open a BCLK via corridor."""

import argparse
from pathlib import Path

import pcbnew


def add_track(board, net, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(start)
    track.SetEnd(end)
    track.SetWidth(pcbnew.FromMM(0.16))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(net)
    board.Add(track)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "board", nargs="?", type=Path,
        default=Path("boards/HAT/layout/layout.kicad_pcb"),
    )
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    footprint = board.FindFootprintByReference("C11")
    old_position = footprint.GetPosition()
    expected = pcbnew.VECTOR2I_MM(137.0, 70.5)
    if old_position != expected:
        raise RuntimeError(
            f"expected C11 at (137.0, 70.5), found "
            f"({pcbnew.ToMM(old_position.x)}, {pcbnew.ToMM(old_position.y)})"
        )

    old_pads = [(pad.GetPosition(), pad.GetNet()) for pad in footprint.Pads()]
    footprint.SetPosition(pcbnew.VECTOR2I_MM(137.3, 70.5))
    for (old_pad, net), pad in zip(old_pads, footprint.Pads()):
        add_track(board, net, old_pad, pad.GetPosition())

    pcbnew.SaveBoard(str(args.board), board)
    print("Shifted C11 0.30 mm right and extended both B.Cu pad connections")


if __name__ == "__main__":
    main()
