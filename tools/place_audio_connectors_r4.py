#!/usr/bin/env python3
"""Place the R4 CTIA/output sockets without disturbing unrelated R4 copper."""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def footprint_box(fp, margin=0.25):
    box = fp.GetBoundingBox()
    inflate = pcbnew.FromMM(margin)
    return (box.GetLeft() - inflate, box.GetTop() - inflate,
            box.GetRight() + inflate, box.GetBottom() + inflate)


def place(paths, path, x, y, rotation=0, side="F"):
    fp = paths[path]
    fp.SetPosition(mm(x, y))
    want_back = side == "B"
    if fp.IsFlipped() != want_back:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation)
    fp.Reference().SetLayer(pcbnew.B_Fab if want_back else pcbnew.F_Fab)
    fp.Reference().SetVisible(True)
    return fp


def intersects(item, box):
    item_box = item.GetBoundingBox()
    return not (
        item_box.GetRight() < box[0] or item_box.GetLeft() > box[2]
        or item_box.GetBottom() < box[1] or item_box.GetTop() > box[3]
    )


def remove_targeted_tracks(board, net_names, boxes):
    removed = 0
    for item in list(board.GetTracks()):
        if (item.GetNetname() in net_names
                and (not boxes or any(intersects(item, box) for box in boxes))):
            board.Remove(item)
            removed += 1
    return removed


def add_text(board, text, x, y, rotation=0, size=0.7):
    for drawing in list(board.GetDrawings()):
        if isinstance(drawing, pcbnew.PCB_TEXT) and drawing.GetText() == text:
            board.Remove(drawing)
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(mm(x, y))
    item.SetLayer(pcbnew.F_SilkS)
    item.SetTextSize(mm(size, size))
    item.SetTextThickness(pcbnew.FromMM(0.15))
    item.SetTextAngleDegrees(rotation)
    board.Add(item)


def remove_text(board, texts):
    for drawing in list(board.GetDrawings()):
        if isinstance(drawing, pcbnew.PCB_TEXT) and drawing.GetText() in texts:
            board.Remove(drawing)


def make_board_local_mechanical(fp):
    # Edge-mounted bodies intentionally extend to/past Edge.Cuts. Keep their
    # outline as fabrication geometry and avoid library/silkscreen warnings.
    for graphic in fp.GraphicalItems():
        if graphic.GetLayer() == pcbnew.F_SilkS:
            graphic.SetLayer(pcbnew.F_Fab)
    fp.SetFPID(pcbnew.LIB_ID())


def place_afe():
    board_path = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(board_path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp for fp in board.GetFootprints()}

    moved = (
        "J_MIC2", "JP_MIC2_PIP",
        "R_MIC2_PIP.R", "CH7.C7_IN_AC.C", "CH7.R7_IN_PROTECT.R",
        "CH7.R7_BIAS.R", "CH7.R7_FB.R", "CH8.C8_IN_AC.C",
        "CH8.R8_IN_PROTECT.R", "CH8.R8_BIAS.R", "CH8.R8_FB.R",
        "CH8.D8_ESD",
    )
    boxes = [footprint_box(paths[path]) for path in moved]

    # Channel 8 is the upper socket beside its breakout header; channel 7 is
    # directly below it beside the relocated channel-7 input network.
    make_board_local_mechanical(place(paths, "J_MIC2_SOCKET", 185.0, 48.5, 180))
    make_board_local_mechanical(place(paths, "J_MIC1_SOCKET", 185.0, 57.0, 180))
    # Keep the lower-right fiducial clear of the channel-8 input escape route.
    place(paths, "FID3.FID", 181.5, 74.5)
    place(paths, "J_MIC2", 166.0, 45.2)
    place(paths, "JP_MIC2_PIP", 173.0, 64.0)
    place(paths, "R_MIC2_PIP.R", 176.8, 64.0)

    place(paths, "CH7.C7_IN_AC.C", 168.0, 58.5)
    place(paths, "CH7.R7_IN_PROTECT.R", 168.0, 55.0, 90)
    place(paths, "CH7.R7_BIAS.R", 168.0, 63.5, 90)
    place(paths, "CH7.R7_FB.R", 169.5, 67.0)
    place(paths, "CH8.C8_IN_AC.C", 178.0, 58.5, 0, "B")
    place(paths, "CH8.R8_IN_PROTECT.R", 179.5, 54.8, 90, "B")
    place(paths, "CH8.R8_BIAS.R", 182.0, 64.0, 90)
    place(paths, "CH8.R8_FB.R", 182.0, 67.5)
    place(paths, "CH8.D8_ESD", 176.0, 53.5, 90, "B")

    boxes.extend(footprint_box(paths[path]) for path in moved)
    removed = remove_targeted_tracks(
        board,
        {
            "ALT_CH8_MIC", "MIC2_PIP", "PIP_3V3", "PICKUP_7",
            "PICKUP_8", "CH7.CH7_AC_IN", "CH8.CH8_AC_IN", "VREF",
            "U2_IN7_P", "U2_IN7_N", "U2_OUT7",
            "U2_IN8_P", "U2_IN8_N", "U2_OUT8",
        },
        boxes,
    )
    pcbnew.SaveBoard(str(board_path), board)
    print(f"AFE: placed CTIA sockets and custom-wiring holes; removed {removed} local track/via items")


def place_hat():
    board_path = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(board_path))
    # Retain the validated dense-routing process rule used by the R4 HAT.
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(
        pcbnew.FromMM(0.10)
    )
    paths = {fields(fp).get("Path", fp.GetReference()): fp for fp in board.GetFootprints()}

    moved = (
        "J_HEADPHONES", "J_HEADPHONES_BREAKOUT",
        "J_LINE_OUT", "J_LINE_OUT_BREAKOUT",
    )
    boxes = [footprint_box(paths[path]) for path in moved]
    make_board_local_mechanical(place(paths, "J_HEADPHONES", 100.0, 56.0))
    place(paths, "J_HEADPHONES_BREAKOUT", 114.0, 53.5)
    make_board_local_mechanical(place(paths, "J_LINE_OUT", 100.0, 88.0))
    place(paths, "J_LINE_OUT_BREAKOUT", 114.0, 82.5)
    boxes.extend(footprint_box(paths[path]) for path in moved)

    removed = remove_targeted_tracks(
        board,
        {"HEADPHONE_LEFT", "HEADPHONE_RIGHT", "LINE_LEFT", "LINE_RIGHT"},
        (),
    )
    pcbnew.SaveBoard(str(board_path), board)
    print(f"HAT: placed output sockets and custom-wiring holes; removed {removed} local track/via items")


if len(sys.argv) != 2 or sys.argv[1] not in {"AFE", "HAT"}:
    raise SystemExit("usage: place_audio_connectors_r4.py AFE|HAT")
place_afe() if sys.argv[1] == "AFE" else place_hat()
