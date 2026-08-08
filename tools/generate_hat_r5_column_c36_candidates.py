#!/usr/bin/env python3
"""Fine-search C36 after shifting the R5 filter column."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = Path("/tmp/hat_clean_one_open_backup.kicad_pcb")
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "r5-column-c36-candidates"
OUTPUT.mkdir(exist_ok=True)

positions = [(131.9 + 0.05 * x, 71.0 + 0.025 * y)
             for x in range(11) for y in range(13)]
for index, position in enumerate(positions, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    board.FindFootprintByReference("R5").SetPosition(
        pcbnew.VECTOR2I_MM(132.2, 67.8))
    board.FindFootprintByReference("C30").SetPosition(
        pcbnew.VECTOR2I_MM(132.2, 69.6))
    board.FindFootprintByReference("C36").SetPosition(
        pcbnew.VECTOR2I_MM(*position))
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"R5=(132.2,67.8) C30=(132.2,69.6) C36={position}\n"
    )
print(f"Wrote {len(positions)} C36 candidates to {OUTPUT}")
