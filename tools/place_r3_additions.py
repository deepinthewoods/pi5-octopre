#!/usr/bin/env python3
"""Place R3 additions on the routed R2 boards without disturbing proven audio routes."""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def place(board, paths, path, x, y, rotation=0, side="F"):
    fp = paths.get(path)
    if fp is None:
        raise RuntimeError(f"missing footprint path {path}")
    fp.SetPosition(mm(x, y))
    want_back = side == "B"
    if fp.IsFlipped() != want_back:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation)
    fp.Reference().SetLayer(pcbnew.B_Fab if want_back else pcbnew.F_Fab)
    fp.Reference().SetVisible(True)
    return fp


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


def remove_tracks_by_net(board, names):
    removed = 0
    for item in list(board.GetTracks()):
        if item.GetNetname() in names:
            board.Remove(item)
            removed += 1
    return removed


def remove_tracks_under_paths(board, paths, target_paths, margin=0.45):
    inflate = pcbnew.FromMM(margin)
    boxes = []
    for path in target_paths:
        box = paths[path].GetBoundingBox()
        boxes.append((box.GetLeft() - inflate, box.GetTop() - inflate,
                      box.GetRight() + inflate, box.GetBottom() + inflate))
    removed = 0
    for item in list(board.GetTracks()):
        item_box = item.GetBoundingBox()
        left, top = item_box.GetLeft(), item_box.GetTop()
        right, bottom = item_box.GetRight(), item_box.GetBottom()
        if any(not (right < x1 or left > x2 or bottom < y1 or top > y2)
               for x1, y1, x2, y2 in boxes):
            board.Remove(item)
            removed += 1
    return removed


def remove_old_revision_text(board):
    for drawing in list(board.GetDrawings()):
        if not isinstance(drawing, pcbnew.PCB_TEXT):
            continue
        text = drawing.GetText()
        if ("R2" in text or text == "2026-08-05"
                or text.startswith("CONTROLS:")
                or text.startswith("CLEAN 1-8")
                or text.startswith("MONO / GND")
                or text == "PI HAT 8x2 AUDIO - R3"
                or text == "PI-HAT 8x2 AFE - R3"):
            board.Remove(drawing)


def place_hat():
    path = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp
             for fp in board.GetFootprints()}

    # The rounded x=144..146 mm internal camera/display ribbon slot is not
    # required for this product.  Remove only that internal Edge.Cuts loop;
    # the external official HAT outline and its left-edge connector relief are
    # retained unchanged.
    # Remove the obsolete physical-pot traces and temporary nets left by the
    # netlist migration.  The two AC headphone nets are intentionally rerouted
    # directly from their coupling capacitors to the 22R output resistors.
    # Keep the 2x10 controller header at the right edge, parallel to and clear
    # of the AFE stack header.  Both columns remain inside the official HAT
    # outline and are reachable when the AFE is stacked above the HAT.
    place(board, paths, "J_CONTROLS", 161.0, 61.5)

    # Put both low-profile ADCs along the underside lower edge, immediately
    # below the controller header. With pin 1 at the left, channels 1..16 form
    # one ordered horizontal bank and can turn into the vertical connector
    # without crossing. The normal Pi/HAT standoff leaves ample package height.
    place(board, paths, "U_CONTROL_ADC1", 153.0, 92.0, 270, "B")
    place(board, paths, "U_CONTROL_ADC2", 160.0, 92.0, 270, "B")

    # Four isolated 4x100 nF arrays sit between the ADC input row and the end
    # of the two through-hole headers. Their signal-side pads face the ADCs;
    # the opposite pads drop directly into the ground plane.
    for path_name, x in (
        ("C_CTRL_1_4_FILTER_ARRAY", 149.7),
        ("C_CTRL_5_8_FILTER_ARRAY", 153.5),
        ("C_CTRL_9_12_FILTER_ARRAY", 157.3),
        ("C_CTRL_13_16_FILTER_ARRAY", 161.1),
    ):
        place(board, paths, path_name, x, 86.7, 270, "B")

    # Controller-rail filtering occupies the remaining lower-edge strip.
    place(board, paths, "C_ADC1_BYP.C", 150.5, 98.0, 90, "B")
    place(board, paths, "FB2_CONTROLS.FB", 153.0, 98.0, 90, "B")
    place(board, paths, "C_CONTROL_BULK.C", 155.5, 98.0, 90, "B")
    place(board, paths, "C_ADC2_BYP.C", 158.0, 98.0, 90, "B")

    # Relocate the four I2C debug pads and the rear fiducial from the new ADC
    # courtyard into the underside area vacated by ADC1.
    place(board, paths, "TP_I2C0_SCL.TP", 132.0, 55.0, 0, "B")
    place(board, paths, "TP_I2C0_SDA.TP", 136.0, 55.0, 0, "B")
    place(board, paths, "TP_I2C_SCL.TP", 140.0, 55.0, 0, "B")
    place(board, paths, "TP_I2C_SDA.TP", 144.0, 55.0, 0, "B")
    place(board, paths, "FID3.FID", 163.0, 55.0, 0, "B")

    # Retain the top-side fiducial clear of the controller-bus escape.
    place(board, paths, "FID1.FID", 134.0, 97.0)

    title = board.GetTitleBlock()
    title.SetTitle("Pi Audio HAT")
    title.SetRevision("R3")
    title.SetDate("2026-08-06")
    pcbnew.SaveBoard(str(path), board)
    print("HAT: placed R3 controls (run clear_r3_copper.py HAT before routing)")


def place_afe():
    path = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp
             for fp in board.GetFootprints()}

    # Compact standalone-output headers occupy the open left edge.  The RJ45
    # breakout envelope and all eight pickup input headers remain unobstructed.
    place(board, paths, "J_CLEAN_OUT", 103.0, 75.0)
    place(board, paths, "J_MONO_OUT", 169.0, 97.0, 90)

    # Mono summing circuitry is low-profile on the underside.  Input resistors
    # form a straight row to simplify the eight taps from the existing buffer
    # outputs; gain/phase/output parts remain local to U3.
    place(board, paths, "U3_MONO_SUM", 112.0, 75.0, 90, "B")
    place(board, paths, "C7_U3_BYP.C", 116.5, 70.5, 90, "B")
    for number, x in enumerate((116.0, 121.0, 126.0, 131.0,
                                136.0, 141.0, 146.0, 151.0), start=1):
        place(board, paths, f"R_SUM_{number}.R", x,
              90.0 if number == 8 else 87.0, 0, "B")
    place(board, paths, "R_SUM_FEEDBACK.R", 108.5, 70.5, 90, "B")
    place(board, paths, "R_SUM_PHASE_IN.R", 108.5, 75.0, 90, "B")
    place(board, paths, "R_SUM_PHASE_FB.R", 108.5, 79.5, 90, "B")
    place(board, paths, "R_MONO_ISO.R", 112.0, 83.5, 90, "B")
    place(board, paths, "R_MONO_DISCHARGE.R", 169.0, 93.0, 90, "B")
    place(board, paths, "C_MONO_OUT", 179.0, 96.2)

    title = board.GetTitleBlock()
    title.SetRevision("R3")
    title.SetDate("2026-08-06")
    pcbnew.SaveBoard(str(path), board)
    print("AFE: placed R3 outputs (run clear_r3_copper.py AFE before routing)")


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: place_r3_additions.py HAT|AFE")
place_hat() if sys.argv[1] == "HAT" else place_afe()
