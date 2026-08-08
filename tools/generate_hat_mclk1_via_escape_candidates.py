#!/usr/bin/env python3
"""Generate compact MCLK1 escape-via candidates for batch DRC."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
PROJECT = SOURCE.with_suffix(".kicad_pro")
OUTPUT = ROOT / "boards" / "HAT_4L" / "layout" / "mclk-via-candidates-v2"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(net)
    board.Add(track)


positions = [
    (119.15, y) for y in (69.75, 69.85, 69.95, 70.05)
] + [
    (x, y) for x in (118.35, 118.45, 118.55, 118.65, 118.75, 118.85)
    for y in (69.10, 69.20, 69.30, 69.40, 69.50, 69.60)
]
sizes = ((0.50, 0.30), (0.45, 0.20), (0.35, 0.15))
index = 0
for position in positions:
    for diameter, drill in sizes:
        index += 1
        path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
        shutil.copy2(SOURCE, path)
        shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
        board = pcbnew.LoadBoard(str(path))
        net = board.FindNet("MCLK_CODEC1")
        add_track(board, net, (119.15, 69.43), position)
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(*position))
        via.SetWidth(pcbnew.FromMM(diameter))
        via.SetDrill(pcbnew.FromMM(drill))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(net)
        board.Add(via)
        pcbnew.SaveBoard(str(path), board)
        (OUTPUT / f"candidate-{index:03d}.txt").write_text(
            f"position={position} diameter={diameter} drill={drill}\n"
        )
print(f"Wrote {index} candidates to {OUTPUT}")
