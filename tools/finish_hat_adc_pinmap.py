#!/usr/bin/env python3
"""Move the corrected ADC SCL trunk around the retained SDA transition via."""

from pathlib import Path
import math

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"


def point(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def near(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1]) < 0.002


def add_track(board, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.16))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(board.FindNet("I2C_ROOT_SCL"))
    board.Add(track)


def main():
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    start = (150.8187, 92.3629)
    end = (151.9187, 93.4629)
    old = None
    for item in board.GetTracks():
        if (isinstance(item, pcbnew.PCB_VIA)
                or item.GetNetname() != "I2C_ROOT_SCL"
                or item.GetLayer() != pcbnew.B_Cu):
            continue
        a, b = point(item.GetStart()), point(item.GetEnd())
        if ((near(a, start) and near(b, end))
                or (near(a, end) and near(b, start))):
            old = item
            break
    if old is None:
        raise RuntimeError("corrected ADC SCL segment was not found")
    board.Remove(old)
    path = (start, (150.80, 92.00), (152.50, 92.00),
            (152.50, 93.20), end)
    for a, b in zip(path, path[1:]):
        add_track(board, a, b)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    print("Moved corrected ADC SCL trunk around SDA via")


if __name__ == "__main__":
    main()
