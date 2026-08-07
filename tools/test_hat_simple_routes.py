#!/usr/bin/env python3
"""Trial the premium R4 codec ground spokes on the cost HAT."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def add_track(start, end, width=0.20):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(board.FindNet("GND"))
    board.Add(track)


for start, end in (
    ((140.5000, 81.5500), (141.1500, 82.6000)),
):
    add_track(start, end)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added premium R4 ground spokes to the cost HAT")
