#!/usr/bin/env python3
"""Fine-search R5 after relocating its companion capacitor."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = Path("/tmp/hat_clean_one_open_backup.kicad_pcb")
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "r5-fine-move-candidates"
OUTPUT.mkdir(exist_ok=True)

positions = [
    (132.2 + 0.1 * x_index, 67.4 + 0.1 * y_index)
    for x_index in range(9) for y_index in range(16)
]
for index, position in enumerate(positions, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    board.FindFootprintByReference("R5").SetPosition(
        pcbnew.VECTOR2I_MM(*position)
    )
    board.FindFootprintByReference("C30").SetPosition(
        pcbnew.VECTOR2I_MM(129.0, 68.0)
    )
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"R5={position} C30=(129.0, 68.0)\n"
    )
print(f"Wrote {len(positions)} fine R5 candidates to {OUTPUT}")
