#!/usr/bin/env python3
"""Remove selected autorouted nets before rebuilding their routes."""

import argparse
from pathlib import Path

import pcbnew


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "board", nargs="?", type=Path,
        default=Path("boards/HAT/layout/layout.kicad_pcb"),
    )
    parser.add_argument("--nets", nargs="+", default=["GND"])
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    removed = 0
    for item in list(board.GetTracks()):
        if item.GetNetname() in args.nets:
            board.Delete(item)
            removed += 1
    pcbnew.SaveBoard(str(args.board), board)
    print(f"Removed {removed} track/via items from: {', '.join(args.nets)}")


if __name__ == "__main__":
    main()
