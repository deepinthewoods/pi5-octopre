#!/usr/bin/env python3
"""Rip up the local codec-1 SDA branch so SCL and SDA can be rerouted in order."""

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
    removed = 0
    for item in list(board.GetTracks()):
        if item.GetNetname() != "CODEC1_I2C_SDA":
            continue
        if isinstance(item, pcbnew.PCB_VIA) or item.GetLayer() != pcbnew.F_Cu:
            continue
        start, end = item.GetStart(), item.GetEnd()
        if min(start.x, end.x) >= pcbnew.FromMM(131.2329) and min(start.y, end.y) >= pcbnew.FromMM(68.4):
            board.Delete(item)
            removed += 1
    if removed != 4:
        raise RuntimeError(f"expected to remove 4 local SDA tracks, removed {removed}")
    pcbnew.SaveBoard(str(args.board), board)
    print("Removed the four local codec-1 SDA tracks; retained its trunk via at (131.2329, 70.0)")


if __name__ == "__main__":
    main()
