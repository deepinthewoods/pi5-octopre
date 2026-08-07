#!/usr/bin/env python3
"""Place R4 alternate-input additions while retaining proven R3 copper."""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def place(paths, path, x, y, rotation=0, side="F"):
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


def remove_affected_tracks(board, predicate, boxes=()):
    removed = 0
    for item in list(board.GetTracks()):
        box = item.GetBoundingBox()
        left, top = box.GetLeft(), box.GetTop()
        right, bottom = box.GetRight(), box.GetBottom()
        intersects = any(
            not (right < x1 or left > x2 or bottom < y1 or top > y2)
            for x1, y1, x2, y2 in boxes
        )
        if predicate(item.GetNetname()) or intersects:
            board.Remove(item)
            removed += 1
    return removed


def footprint_box(fp, margin=0.35):
    box = fp.GetBoundingBox()
    inflate = pcbnew.FromMM(margin)
    return (box.GetLeft() - inflate, box.GetTop() - inflate,
            box.GetRight() + inflate, box.GetBottom() + inflate)


def remove_tracks_in_boxes(board, boxes):
    removed = 0
    for item in list(board.GetTracks()):
        box = item.GetBoundingBox()
        left, top = box.GetLeft(), box.GetTop()
        right, bottom = box.GetRight(), box.GetBottom()
        if any(not (right < x1 or left > x2 or bottom < y1 or top > y2)
               for x1, y1, x2, y2 in boxes):
            board.Remove(item)
            removed += 1
    return removed


def changed_stack_pad_boxes(stack, pad_numbers):
    boxes = []
    for number in pad_numbers:
        pad = stack.FindPadByNumber(str(number))
        if pad is None:
            raise RuntimeError(f"missing stack pad {number}")
        boxes.append(footprint_box(pad, 0.18))
    return boxes


def remove_revision_text(board, board_kind):
    for drawing in list(board.GetDrawings()):
        if not isinstance(drawing, pcbnew.PCB_TEXT):
            continue
        text = drawing.GetText()
        pos = drawing.GetPosition()
        is_old_input_number = (
            board_kind == "AFE"
            and text in {str(i) for i in range(1, 9)}
            and pos.y < pcbnew.FromMM(52)
        )
        if "R3" in text or "R4" in text or is_old_input_number:
            board.Remove(drawing)


def place_afe():
    path = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp
             for fp in board.GetFootprints()}

    # Clear the old pickup header landings before moving them and disconnect
    # only the stack pads whose R3 ground assignment changed in R4.
    obsolete_pickup_paths = [f"J_IN{i}" for i in range(1, 9) if f"J_IN{i}" in paths]
    affected_boxes = [footprint_box(paths[name]) for name in obsolete_pickup_paths]
    affected_boxes += changed_stack_pad_boxes(
        paths["J_AFE_TO_HAT"], range(2, 17, 2)
    )
    # A single keyed 2x8 footprint gives a mechanically valid 2.54 mm block.
    place(paths, "J_PICKUPS", 128.58, 47.4, 270)

    # The optional user-wiring landings remain accessible along the top edge.
    # Both fitted CTIA microphone sockets are stacked at the upper-right edge
    # with their openings on the board outline and their noses facing right.
    place(paths, "J_ALT_LINE", 146.7, 47.4, 270)
    place(paths, "J_MIC1", 151.0, 47.4, 90)
    place(paths, "J_MIC2", 166.0, 45.2)
    place(paths, "J_MIC1_SOCKET", 185.0, 48.5, 180)
    place(paths, "J_MIC2_SOCKET", 185.0, 57.0, 180)

    # ESD and microphone cut links remain close to the edge landings. The
    # shared low-noise LDO occupies the otherwise open gap beside the stack.
    place(paths, "D_ALT_ESD_1", 138.5, 53.2, 90, "B")
    place(paths, "D_ALT_ESD_2", 143.5, 53.2, 90, "B")
    place(paths, "JP_MIC1_PIP", 150.5, 51.2)
    place(paths, "R_MIC1_PIP.R", 154.3, 51.2)
    place(paths, "JP_MIC2_PIP", 173.0, 64.0)
    place(paths, "R_MIC2_PIP.R", 176.8, 64.0)

    place(paths, "U_PIP_LDO", 158.5, 54.0, 90)
    place(paths, "C_PIP_LDO_IN.C", 155.5, 57.2, 90)
    place(paths, "C_PIP_LDO_OUT.C", 161.5, 57.2, 90)
    place(paths, "C_PIP_LDO_BYPASS.C", 158.5, 58.2)
    place(paths, "TP_PIP_3V3.TP", 163.8, 57.2)
    # D7 is an unpopulated pickup-protection option; putting its landing on
    # the reverse side clears the accessible MIC2 plug-in-power cut link.
    place(paths, "CH7.D7_ESD", 167.5, 53.5, 90, "B")
    place(paths, "CH8.D8_ESD", 176.0, 53.5, 90, "B")

    # The lower jack occupies the former channel-8 input-component strip.
    # Low-profile input parts move to the reverse side beneath it; channel 7
    # shifts just inboard. The bias/feedback parts sit immediately below the
    # jack courtyard and retain short connections to the op-amp inputs.
    place(paths, "CH7.C7_IN_AC.C", 168.0, 58.5)
    place(paths, "CH7.R7_IN_PROTECT.R", 168.0, 55.0, 90)
    place(paths, "CH7.R7_BIAS.R", 168.0, 63.5, 90)
    place(paths, "CH7.R7_FB.R", 169.5, 67.0)
    place(paths, "CH8.C8_IN_AC.C", 178.0, 58.5, 0, "B")
    place(paths, "CH8.R8_IN_PROTECT.R", 179.5, 54.8, 90, "B")
    place(paths, "CH8.R8_BIAS.R", 182.0, 64.0, 90)
    place(paths, "CH8.R8_FB.R", 182.0, 67.5)

    # These bare test pads move to the reverse copper side so the LDO can sit
    # in the channel-6/channel-7 gap without adding a second-side component.
    for number, y in enumerate((60.5, 63.0, 65.5, 68.0), start=1):
        place(paths, f"TP_CH{number}.TP", 163.0, y, side="B")

    # Clear legacy copper beneath every newly placed R4 part before routing.
    for name in (
        "J_PICKUPS", "J_ALT_LINE", "J_MIC1", "J_MIC2",
        "J_MIC1_SOCKET", "J_MIC2_SOCKET", "D_ALT_ESD_1",
        "D_ALT_ESD_2", "JP_MIC1_PIP", "R_MIC1_PIP.R", "JP_MIC2_PIP",
        "R_MIC2_PIP.R", "U_PIP_LDO", "C_PIP_LDO_IN.C",
        "C_PIP_LDO_OUT.C", "C_PIP_LDO_BYPASS.C", "TP_PIP_3V3.TP",
        "TP_CH1.TP", "TP_CH2.TP", "TP_CH3.TP", "TP_CH4.TP",
        "CH7.C7_IN_AC.C", "CH7.R7_IN_PROTECT.R", "CH7.R7_BIAS.R",
        "CH7.R7_FB.R", "CH7.D7_ESD", "CH8.C8_IN_AC.C",
        "CH8.R8_IN_PROTECT.R", "CH8.R8_BIAS.R", "CH8.R8_FB.R",
        "CH8.D8_ESD",
    ):
        affected_boxes.append(footprint_box(paths[name]))

    title = board.GetTitleBlock()
    title.SetTitle("Pi Audio AFE")
    title.SetRevision("R4")
    title.SetDate("2026-08-06")

    removed = remove_affected_tracks(
        board,
        lambda name: name.startswith(("PICKUP_", "ALT_CH", "MIC"))
        or name in {"PIP_3V3", "PIP_LDO_BYPASS", "U2_IN7_P", "U2_IN8_P"},
        affected_boxes,
    )
    pcbnew.SaveBoard(str(path), board)

    print(f"AFE: placed R4 additions; removed {removed} affected track/via items")


def place_hat():
    path = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(path))
    paths = {fields(fp).get("Path", fp.GetReference()): fp
             for fp in board.GetFootprints()}

    # Retain the proven R3 dense-routing rule used by this four-layer board.
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(
        pcbnew.FromMM(0.10)
    )

    affected_boxes = changed_stack_pad_boxes(paths["J_AFE"], range(2, 17, 2))

    # JLC-assembled PJ-313D-6A sockets replace the former hand-soldered
    # through-hole jacks. Their openings sit on the HAT's left edge; the DNP
    # 2.54 mm landings expose L/R/GND for arbitrary wired sockets.
    place(paths, "J_HEADPHONES", 100.0, 56.0)
    place(paths, "J_HEADPHONES_BREAKOUT", 114.0, 53.5)
    place(paths, "J_LINE_OUT", 100.0, 88.0)
    place(paths, "J_LINE_OUT_BREAKOUT", 114.0, 82.5)
    for component in (
        "J_HEADPHONES", "J_HEADPHONES_BREAKOUT",
        "J_LINE_OUT", "J_LINE_OUT_BREAKOUT",
    ):
        affected_boxes.append(footprint_box(paths[component]))
    # Keep all alternate-input parts on the HAT underside beside their codec.
    # Each pair is ordered coupling capacitor -> 1k -> codec, with the C0G RF
    # shunt immediately at the codec-side resistor pad.
    codec_locations = {
        1: (142.3, 66.7),
        2: (125.8, 66.7),
        3: (128.0, 81.7),
        4: (142.3, 81.7),
    }
    alt_index = 0
    for channel, (x, y) in codec_locations.items():
        for suffix, dy in (("LIN2", 0.0), ("RIN2", 1.6)):
            place(paths, f"CODEC{channel}.R{channel}_{suffix}.R", x, y + dy,
                  side="B")
            # The coupling capacitors form a top-side bank immediately beside
            # the eight alternate-input stack pads.
            place(paths, f"CODEC{channel}.C{channel}_{suffix}_AC.C", 149.0,
                  61.0 + 2.54 * alt_index, 0, "F")
            place(paths, f"CODEC{channel}.C{channel}_{suffix}_RF.C", x - 3.4,
                  y + dy, 0, "B")
            alt_index += 1

    # Codec 1's RIN2 series part sits in the open upper-right underside
    # corridor. Keeping it out of the QFN escape fanout preserves all four
    # closely spaced DAC output routes without requiring a jumper.
    place(paths, "CODEC1.R1_RIN2.R", 152.0, 59.0, 180, "B")

    # Remove established tracks only where the new filter parts physically
    # sit. This retains the rest of the dense R3 four-layer routing.
    for channel in range(1, 5):
        for suffix in ("LIN2", "RIN2"):
            for component in (
                f"CODEC{channel}.R{channel}_{suffix}.R",
                f"CODEC{channel}.C{channel}_{suffix}_AC.C",
                f"CODEC{channel}.C{channel}_{suffix}_RF.C",
            ):
                affected_boxes.append(footprint_box(paths[component]))

    # Move the top-side assembly fiducial into the open upper-right corridor;
    # its former R3 position conflicts with the new alternate-input fanout.
    place(paths, "FID2.FID", 169.0, 60.0)
    affected_boxes.append(footprint_box(paths["FID2.FID"]))

    title = board.GetTitleBlock()
    title.SetTitle("Pi Audio HAT")
    title.SetRevision("R4")
    title.SetDate("2026-08-06")

    removed = remove_affected_tracks(
        board,
        lambda name: name.startswith("ALT_CH")
        or "LIN2" in name or "RIN2" in name
        or name in {"HEADPHONE_LEFT", "HEADPHONE_RIGHT", "LINE_LEFT", "LINE_RIGHT"},
        affected_boxes,
    )
    pcbnew.SaveBoard(str(path), board)

    print(f"HAT: placed R4 alternate-input filters; removed {removed} affected track/via items")


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: place_r4_additions.py HAT|AFE")
place_hat() if sys.argv[1] == "HAT" else place_afe()
