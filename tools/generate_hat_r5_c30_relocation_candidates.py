#!/usr/bin/env python3
"""Search a legal companion C30 site after moving HAT R5 down/right."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = Path("/tmp/hat_clean_one_open_backup.kicad_pcb")
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "r5-c30-relocation-candidates"
OUTPUT.mkdir(exist_ok=True)

positions = [
    (126.0 + 0.5 * x_index, 63.0 + 0.5 * y_index)
    for x_index in range(14) for y_index in range(23)
]
for index, position in enumerate(positions, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    board.FindFootprintByReference("R5").SetPosition(
        pcbnew.VECTOR2I_MM(132.80, 68.00)
    )
    board.FindFootprintByReference("C30").SetPosition(
        pcbnew.VECTOR2I_MM(*position)
    )
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(
        f"R5=(132.8, 68.0) C30={position}\n"
    )
print(f"Wrote {len(positions)} C30 candidates to {OUTPUT}")
