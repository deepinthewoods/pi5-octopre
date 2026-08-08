#!/usr/bin/env python3
"""Move HAT R5 down/right to improve header-side assembly clearance."""

from pathlib import Path
import argparse
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"

parser = argparse.ArgumentParser()
parser.add_argument("--board", type=Path, default=DEFAULT_BOARD)
parser.add_argument("--output", type=Path)
args = parser.parse_args()
output = args.output or args.board
if output != args.board:
    shutil.copy2(args.board, output)

board = pcbnew.LoadBoard(str(output))
r5 = board.FindFootprintByReference("R5")
if r5 is None:
    raise RuntimeError("R5 not found")
old = r5.GetPosition()
old_mm = pcbnew.ToMM(old.x), pcbnew.ToMM(old.y)
if abs(old_mm[0] - 132.1) > 0.01 or abs(old_mm[1] - 67.3) > 0.01:
    raise RuntimeError(f"unexpected R5 origin {old_mm}")
r5.SetPosition(pcbnew.VECTOR2I_MM(132.20, 67.80))
# Preserve the filter column's spacing by shifting its adjacent capacitors by
# the same small vector. This avoids lengthening the high-impedance filtered
# node or pushing R5 into the codec's digital fan-out.
c30 = board.FindFootprintByReference("C30")
c30.SetPosition(pcbnew.VECTOR2I_MM(132.20, 69.60))
c36 = board.FindFootprintByReference("C36")
c36.SetPosition(pcbnew.VECTOR2I_MM(132.10, 71.10))
pcbnew.SaveBoard(str(output), board)
print(f"Shifted R5/C30/C36 down 0.5 mm and right 0.1 mm in {output}")
