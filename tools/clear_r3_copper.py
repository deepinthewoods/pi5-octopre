#!/usr/bin/env python3
"""Clear pre-R3 copper beneath newly placed footprints before autorouting.

Run this once after ``place_r3_additions.py`` and before exporting the DSN.
Keeping placement and deletion in separate pcbnew processes avoids stale SWIG
wrappers after footprint flips on KiCad 9.
"""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def clear(board_name):
    board_path = ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(board_path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp
             for fp in board.GetFootprints()}

    if board_name == "HAT":
        targets = {
            "J_CONTROLS", "U_CONTROL_ADC1", "U_CONTROL_ADC2",
            "C_ADC1_BYP.C", "C_ADC2_BYP.C", "FB2_CONTROLS.FB",
            "C_CONTROL_BULK.C", "FID1.FID", "FID3.FID",
            "TP_I2C0_SCL.TP", "TP_I2C0_SDA.TP",
            "TP_I2C_SCL.TP", "TP_I2C_SDA.TP",
            "C_CTRL_1_4_FILTER_ARRAY", "C_CTRL_5_8_FILTER_ARRAY",
            "C_CTRL_9_12_FILTER_ARRAY", "C_CTRL_13_16_FILTER_ARRAY",
        }
        obsolete_nets = {"HP_L_AC", "HP_R_AC"}
    else:
        targets = {
            "J_CLEAN_OUT", "J_MONO_OUT", "U3_MONO_SUM", "C7_U3_BYP.C",
            "R_SUM_FEEDBACK.R", "R_SUM_PHASE_IN.R", "R_SUM_PHASE_FB.R",
            "R_MONO_ISO.R", "R_MONO_DISCHARGE.R", "C_MONO_OUT",
            *(f"R_SUM_{n}.R" for n in range(1, 9)),
        }
        obsolete_nets = set()

    margin = pcbnew.FromMM(0.45)
    boxes = []
    for target in targets:
        fp = paths[target]
        box = fp.GetBoundingBox()
        boxes.append((box.GetLeft() - margin, box.GetTop() - margin,
                      box.GetRight() + margin, box.GetBottom() + margin))

    remove = []
    for item in board.GetTracks():
        box = item.GetBoundingBox()
        left, top = box.GetLeft(), box.GetTop()
        right, bottom = box.GetRight(), box.GetBottom()
        intersects = any(
            not (right < x1 or left > x2 or bottom < y1 or top > y2)
            for x1, y1, x2, y2 in boxes
        )
        if item.GetNetname() in obsolete_nets or intersects:
            remove.append(item)

    for item in remove:
        board.Remove(item)
    pcbnew.SaveBoard(str(board_path), board)
    print(f"{board_name}: removed {len(remove)} pre-R3 track/via items")


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: clear_r3_copper.py HAT|AFE")
clear(sys.argv[1])
