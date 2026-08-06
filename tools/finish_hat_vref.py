#!/usr/bin/env python3
"""Join the final B.Cu VREF escape segment to the filled C68 pad via."""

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
    track.SetStart(pcbnew.VECTOR2I_MM(140.08, 83.25))
    track.SetEnd(pcbnew.VECTOR2I_MM(140.5, 83.45))
    track.SetWidth(pcbnew.FromMM(0.16))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(board.FindNet("CODEC4.CODEC4_VREF"))
    board.Add(track)
    pcbnew.SaveBoard(str(args.board), board)
    print("Joined the VREF B.Cu escape to the filled C68 pad via")


if __name__ == "__main__":
    main()
