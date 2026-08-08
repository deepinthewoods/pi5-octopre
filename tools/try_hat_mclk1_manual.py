#!/usr/bin/env python3
"""Generate explicit MCLK_CODEC1 crossover candidates for DRC selection."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
OUTPUT = Path("/tmp/hat-mclk1-candidates")
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, layer, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(layer)
    track.SetNet(net)
    board.Add(track)


def add_via(board, net, point):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*point))
    via.SetWidth(pcbnew.FromMM(0.50))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)


source_escapes = [
    [(119.15, 69.43), (118.55, 69.43), (117.45, 70.53), (116.25, 70.53)],
    [(119.15, 69.43), (118.55, 69.43), (116.55, 71.43)],
    [(119.15, 69.43), (118.40, 69.43), (116.40, 67.43)],
    [(119.15, 69.43), (118.85, 69.73), (118.85, 70.15),
     (113.50, 70.15)],
    [(119.15, 69.43), (118.85, 69.73), (118.85, 70.15),
     (113.50, 70.15), (113.50, 72.50)],
    [(119.15, 69.43), (118.75, 69.83), (118.75, 70.20),
     (112.50, 70.20)],
]
goal_escapes = [
    [(140.825, 52.50), (140.825, 54.00)],
    [(140.825, 52.50), (141.50, 53.175), (141.50, 54.00)],
    [(140.825, 52.50), (140.825, 51.00)],
]
doglegs = [
    lambda a, b: [a, (a[0], 74.0), (b[0], 74.0), b],
    lambda a, b: [a, (112.0, a[1]), (112.0, b[1]), b],
    lambda a, b: [a, (a[0], 58.0), (b[0], 58.0), b],
    lambda a, b: [a, b],
]

index = 0
for source_escape in source_escapes:
    for goal_escape in goal_escapes:
        for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            for dogleg in doglegs:
                index += 1
                target = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
                shutil.copy2(SOURCE, target)
                board = pcbnew.LoadBoard(str(target))
                net = board.FindNet("MCLK_CODEC1")
                for start, end in zip(source_escape, source_escape[1:]):
                    add_track(board, net, pcbnew.F_Cu, start, end)
                for start, end in zip(goal_escape, goal_escape[1:]):
                    add_track(board, net, pcbnew.F_Cu, start, end)
                source_via = source_escape[-1]
                goal_via = goal_escape[-1]
                add_via(board, net, source_via)
                add_via(board, net, goal_via)
                middle = dogleg(source_via, goal_via)
                for start, end in zip(middle, middle[1:]):
                    add_track(board, net, layer, start, end)
                pcbnew.SaveBoard(str(target), board)
print(f"Wrote {index} candidates to {OUTPUT}")
