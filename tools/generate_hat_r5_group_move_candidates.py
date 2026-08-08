#!/usr/bin/env python3
"""Shift R5 and its two adjacent filter capacitors as one compact group."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = Path("/tmp/hat_clean_one_open_backup.kicad_pcb")
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "r5-group-move-candidates"
OUTPUT.mkdir(exist_ok=True)

offsets = [
    (0.4 + 0.2 * x_index, 0.4 + 0.2 * y_index)
    for x_index in range(11) for y_index in range(16)
]
origins = {"R5": (132.1, 67.3), "C30": (132.1, 69.1),
           "C36": (132.1, 70.9)}
for index, (dx, dy) in enumerate(offsets, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    for reference, (x, y) in origins.items():
        board.FindFootprintByReference(reference).SetPosition(
            pcbnew.VECTOR2I_MM(x + dx, y + dy)
        )
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"offset=({dx}, {dy}) R5=({132.1 + dx}, {67.3 + dy})\n"
    )
print(f"Wrote {len(offsets)} group candidates to {OUTPUT}")
