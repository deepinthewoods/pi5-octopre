#!/usr/bin/env python3
"""Replace R3 silkscreen identifiers and add R4 connector labels."""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add_text(board, text, x, y, size=0.8, rotation=0,
             layer=pcbnew.F_SilkS, justify=None):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(mm(x, y))
    item.SetLayer(layer)
    item.SetTextSize(mm(size, size))
    item.SetTextThickness(pcbnew.FromMM(max(0.15, size * 0.15)))
    item.SetTextAngleDegrees(rotation)
    if layer == pcbnew.B_SilkS:
        item.SetMirrored(True)
    if justify == "left":
        item.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(item)


def remove_old_text(board, board_kind):
    for drawing in list(board.GetDrawings()):
        if not isinstance(drawing, pcbnew.PCB_TEXT):
            continue
        text = drawing.GetText()
        pos = drawing.GetPosition()
        old_number = (
            board_kind == "AFE"
            and text in {str(i) for i in range(1, 9)}
            and pos.y < pcbnew.FromMM(52)
        )
        if "R3" in text or "R4" in text or old_number:
            board.Remove(drawing)


def label_afe():
    path = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    remove_old_text(board, "AFE")
    add_text(board, "PICKUPS 1-8", 109.5, 45.8, 0.65, justify="left")
    add_text(board, "ALT LINE 1-6", 134.0, 45.8, 0.65, justify="left")
    add_text(board, "MIC1", 149.5, 45.8, 0.65, justify="left")
    add_text(board, "MIC2", 166.5, 45.8, 0.65, justify="left")
    add_text(board, "PIP ON: CUT JP1/JP2 TO DISABLE", 132.0, 99.5, 0.62,
             justify="left")
    add_text(board, "PI-HAT 8x2 AFE - R4", 118.0, 98.7, 0.7,
             justify="left")
    pcbnew.SaveBoard(str(path), board)


def label_hat():
    path = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    remove_old_text(board, "HAT")
    add_text(board, "PI HAT 8x2 AUDIO - R4", 126.0, 75.0, 0.8,
             layer=pcbnew.B_SilkS, justify="left")
    pcbnew.SaveBoard(str(path), board)


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: label_r4_boards.py HAT|AFE")
label_hat() if sys.argv[1] == "HAT" else label_afe()
