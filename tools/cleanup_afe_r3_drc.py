#!/usr/bin/env python3
"""Remove redundant R2 stubs and obsolete AFE R3 silkscreen."""

from pathlib import Path
import math
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
items = list(board.GetTracks())


def xy(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def near(a, b):
    return math.dist(a, b) < 0.01


segments = {
    ("VREF", (148.0, 89.9958), (151.8834, 89.9958)),
    ("U2_IN5_P", (163.5902, 89.4413), (151.3917, 89.4413)),
    ("U2_IN5_N", (163.4806, 90.7113), (150.6522, 90.7113)),
    ("U2_OUT5", (141.164, 69.6256), (141.164, 82.8401)),
    ("U2_OUT5", (163.423, 91.9237), (150.2476, 91.9237)),
    ("GND", (102.0, 46.0), (103.0, 46.0)),
}
for item in items:
    net = item.GetNetname()
    if isinstance(item, pcbnew.PCB_VIA):
        at = xy(item.GetPosition())
        if ((net == "AFE_9V" and near(at, (107.9765, 88.3162)))
                or (net == "U2_OUT5" and near(at, (150.2476, 91.9237)))
                or (net == "GND" and near(at, (147.681571, 88.229246)))):
            board.Remove(item)
        continue
    a, b = xy(item.GetStart()), xy(item.GetEnd())
    if any(net == wanted and ((near(a, start) and near(b, end))
                              or (near(a, end) and near(b, start)))
           for wanted, start, end in segments):
        board.Remove(item)

pcbnew.SaveBoard(str(PATH), board)
print("AFE: removed redundant stubs")
