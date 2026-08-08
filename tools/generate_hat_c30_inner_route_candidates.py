#!/usr/bin/env python3
"""Generate inner-layer routes from relocated C30 to its existing trunk via."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "r5-fine-move-candidates" / "candidate-005.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "c30-inner-route-candidates"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, layer, first, second):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(layer)
    item.SetNet(net)
    board.Add(item)


def add_via(board, net, position):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*position))
    item.SetWidth(pcbnew.FromMM(0.50))
    item.SetDrill(pcbnew.FromMM(0.30))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(net)
    board.Add(item)


starts = [(127.4 + 0.2 * x, 67.4 + 0.2 * y)
          for x in range(5) for y in range(7)]
goal = (132.0852, 72.2693)
index = 0
for start in starts:
    for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        for mode in range(3):
            index += 1
            path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
            shutil.copy2(SOURCE, path)
            shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
            board = pcbnew.LoadBoard(str(path))
            net = board.FindNet("CODEC2.CODEC2_LIN1_FILTERED")
            add_track(board, net, pcbnew.F_Cu, (128.225, 68.0), start)
            add_via(board, net, start)
            if mode == 0:
                route = (start, goal)
            elif mode == 1:
                route = (start, (start[0], goal[1]), goal)
            else:
                route = (start, (goal[0], start[1]), goal)
            for first, second in zip(route, route[1:]):
                add_track(board, net, layer, first, second)
            pcbnew.SaveBoard(str(path), board)
            (OUTPUT / f"candidate-{index:03d}.txt").write_text(
                f"start={start} layer={board.GetLayerName(layer)} mode={mode} route={route}\n"
            )
print(f"Wrote {index} C30 inner-route candidates to {OUTPUT}")
