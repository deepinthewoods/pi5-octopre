#!/usr/bin/env python3
"""Remove four R3 layer transitions that need a second routing pass."""

from pathlib import Path
import math
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))


def xy(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def near(a, b):
    return math.dist(a, b) < 0.01


via_targets = {
    ("VREF", (148.0, 89.5)),
    ("U1_OUT2", (118.975, 71.1)),
    ("U2_OUT7", (159.73, 84.89)),
    ("MONO_OUT", (169.0, 94.225)),
}
segment_targets = {
    ("VREF", (148.0, 89.3269), (148.0, 89.5)),
    ("U2_OUT7", (159.675, 84.79), (159.73, 84.89)),
    ("MONO_OUT", (169.0, 93.825), (169.0, 94.225)),
}
for item in list(board.GetTracks()):
    net = item.GetNetname()
    if isinstance(item, pcbnew.PCB_VIA):
        at = xy(item.GetPosition())
        if any(net == wanted and near(at, position)
               for wanted, position in via_targets):
            board.Remove(item)
        continue
    a, b = xy(item.GetStart()), xy(item.GetEnd())
    if any(net == wanted and ((near(a, start) and near(b, end))
                              or (near(a, end) and near(b, start)))
           for wanted, start, end in segment_targets):
        board.Remove(item)

pcbnew.SaveBoard(str(PATH), board)
print("AFE: cleared four crowded transitions")
