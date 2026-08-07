#!/usr/bin/env python3
"""Remove the fragmented auxiliary F.Cu pour; In1 remains the reference."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
removed = 0
for zone in list(board.Zones()):
    if zone.GetZoneName() == "GND_TOP":
        board.Remove(zone)
        removed += 1

if removed != 1:
    raise RuntimeError(f"expected one GND_TOP zone, removed {removed}")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Removed fragmented GND_TOP; solid GND_PLANE_IN1 remains")
