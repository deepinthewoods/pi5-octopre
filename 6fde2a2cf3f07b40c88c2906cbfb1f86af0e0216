#!/usr/bin/env python3
"""Resolve obsolete/overlapping AFE R3 text in a fresh pcbnew process."""

from pathlib import Path
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
board.GetTitleBlock().SetTitle("Pi HAT 8x2 Audio AFE")
for drawing in list(board.GetDrawings()):
    if not isinstance(drawing, pcbnew.PCB_TEXT):
        continue
    if drawing.GetText() == "PI-HAT 8x2 AFE":
        board.Remove(drawing)
    elif drawing.GetText() == "2-7 = CH1-CH6":
        drawing.SetPosition(pcbnew.VECTOR2I_MM(162.0, 98.7))
pcbnew.SaveBoard(str(PATH), board)
print("AFE: updated R3 silkscreen")
