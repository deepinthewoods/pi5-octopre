#!/usr/bin/env python3
"""Generate surface doglegs joining relocated C30 directly to R5."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "r5-fine-move-candidates" / "candidate-005.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "c30-surface-route-candidates"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, first, second):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(pcbnew.F_Cu)
    item.SetNet(net)
    board.Add(item)


start = (128.225, 68.0)
goal = (133.025, 67.8)
routes = [(start, goal)]
for y in [63.0 + 0.1 * value for value in range(111)]:
    routes.append((start, (start[0], y), (goal[0], y), goal))
for x in [126.0 + 0.1 * value for value in range(91)]:
    routes.append((start, (x, start[1]), (x, goal[1]), goal))

for index, route in enumerate(routes, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    net = board.FindNet("CODEC2.CODEC2_LIN1_FILTERED")
    for first, second in zip(route, route[1:]):
        add_track(board, net, first, second)
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(f"route={route}\n")
print(f"Wrote {len(routes)} C30 surface-route candidates to {OUTPUT}")
