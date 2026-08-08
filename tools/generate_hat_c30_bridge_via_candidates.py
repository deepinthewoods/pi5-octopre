#!/usr/bin/env python3
"""Find legal standard-via landings for the relocated C30-to-R5 bridge."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "r5-fine-move-candidates" / "candidate-005.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "c30-bridge-via-candidates"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, first, second):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(pcbnew.F_Cu)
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


candidates = []
for x in [127.2 + 0.2 * value for value in range(6)]:
    for y in [67.2 + 0.2 * value for value in range(9)]:
        candidates.append(("start", (128.225, 68.0), (x, y)))
for x in [133.2 + 0.2 * value for value in range(8)]:
    for y in [67.0 + 0.2 * value for value in range(12)]:
        candidates.append(("goal", (133.025, 67.8), (x, y)))

for index, (kind, pad, position) in enumerate(candidates, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    net = board.FindNet("CODEC2.CODEC2_LIN1_FILTERED")
    add_track(board, net, pad, position)
    add_via(board, net, position)
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"kind={kind} pad={pad} via={position}\n"
    )
print(f"Wrote {len(candidates)} bridge-via candidates to {OUTPUT}")
