#!/usr/bin/env python3
"""Generate down/right R5 placement candidates for batch DRC."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = Path("/tmp/hat_clean_one_open_backup.kicad_pcb")
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "r5-move-candidates-v2"
OUTPUT.mkdir(exist_ok=True)

positions = [
    (132.4 + 0.4 * x_index, 67.7 + 0.4 * y_index)
    for x_index in range(8) for y_index in range(16)
]
for index, position in enumerate(positions, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    r5 = board.FindFootprintByReference("R5")
    r5.SetPosition(pcbnew.VECTOR2I_MM(*position))
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"position={position}\n"
    )
print(f"Wrote {len(positions)} R5 candidates to {OUTPUT}")
