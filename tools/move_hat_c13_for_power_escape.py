#!/usr/bin/env python3
"""Rotate C13 in place to open a parallel U1 power/clock corridor."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
BACKUP_PATH = LAYOUT / "layout_before_c13_move.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
c13 = board.FindFootprintByReference("C13")
position = c13.GetPosition()
if (round(pcbnew.ToMM(position.x), 3), round(pcbnew.ToMM(position.y), 3)) != (120.8, 70.5):
    raise RuntimeError("C13 is not at the expected pre-move position")

shutil.copy2(BOARD_PATH, BACKUP_PATH)
c13.SetOrientationDegrees(270.0)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Rotated C13 90 degrees clockwise in place")
