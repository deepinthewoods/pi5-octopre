#!/usr/bin/env python3
"""Join the RJ45 shell pads before autorouting the remaining AFE nets."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
shield = board.FindNet("RJ45_SHIELD")


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add(start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(point(*start))
    track.SetEnd(point(*end))
    track.SetLayer(pcbnew.F_Cu)
    track.SetWidth(pcbnew.FromMM(0.25))
    track.SetNet(shield)
    board.Add(track)


# Bottom-mounting mirrors the footprint, placing the two same-number SH pads at
# x=102.31 and x=118.57. Join them below the signal-pin field on the free top
# layer so the autorouter need not solve a route through the connector itself.
path = [(102.31, 92.89), (102.31, 97.5), (118.57, 97.5), (118.57, 92.89)]
for start, end in zip(path, path[1:]):
    add(start, end)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Joined RJ45 shield pads on F.Cu")
