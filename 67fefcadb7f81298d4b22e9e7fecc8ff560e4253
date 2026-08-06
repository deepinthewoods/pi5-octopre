#!/usr/bin/env python3
"""Join the final In2 PI_GPIO13 segment to its footswitch resistor via."""

import argparse
from pathlib import Path

import pcbnew


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "board", nargs="?", type=Path,
        default=Path("boards/HAT/layout/layout.kicad_pcb"),
    )
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(119.35, 93.495))
    track.SetEnd(pcbnew.VECTOR2I_MM(119.175, 94.0))
    track.SetWidth(pcbnew.FromMM(0.16))
    track.SetLayer(pcbnew.In2_Cu)
    track.SetNet(board.FindNet("PI_GPIO13"))
    board.Add(track)
    pcbnew.SaveBoard(str(args.board), board)
    print("Joined PI_GPIO13 to its footswitch resistor via on In2.Cu")


if __name__ == "__main__":
    main()
