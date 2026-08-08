#!/usr/bin/env python3
"""Deterministically place the cost-reduced R4 AFE on two copper layers.

The placement is organised around the actual TL074 pinout: the two quad
buffers sit directly below their four pickup inputs, feedback and isolation
parts stay at the op-amp pins, and the mono summing-node parts form a compact
bank beside U3.  The two CTIA sockets are spaced 14 mm apart and each
MIC/PIP/GND breakout is directly behind, and aligned with, its socket.
"""

import argparse
from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument(
    "--board",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb",
)
args = parser.parse_args()
BOARD_PATH = args.board.resolve()
board = pcbnew.LoadBoard(str(BOARD_PATH))
if board is None:
    raise RuntimeError(f"failed to load {BOARD_PATH}")

board.SetCopperLayerCount(2)


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


paths = {fields(fp).get("Path", fp.GetReference()): fp for fp in board.GetFootprints()}
placed = set()


def place(path, x, y, rotation=0, side="F"):
    fp = paths.get(path)
    if fp is None:
        raise RuntimeError(f"missing footprint path {path}")
    fp.SetPosition(mm(x, y))
    # The production AFE is assembled on one SMT side only.  Through-hole
    # connectors retain their explicitly requested insertion side, while
    # every SMD footprint is forced onto B.Cu regardless of the historical
    # placement-side argument below.
    is_through_hole = bool(fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE)
    want_back = side == "B" if is_through_hole else True
    if fp.IsFlipped() != want_back:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation)
    fp.Reference().SetLayer(pcbnew.B_Fab if want_back else pcbnew.F_Fab)
    fp.Reference().SetVisible(True)
    placed.add(path)
    return fp


def add_text(text, x, y, size=0.8, rotation=0, layer=pcbnew.F_SilkS,
             justify=None):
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


def add_routing_keepout(name, layer, points):
    zone = pcbnew.ZONE(board)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in points:
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    zone.SetZoneName(name)
    zone.SetIsRuleArea(True)
    zone.SetLayer(layer)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    zone.SetDoNotAllowCopperPour(False)
    board.Add(zone)


if board.Tracks():
    raise RuntimeError("place_afe.py requires a fresh unrouted generated layout")
for zone in list(board.Zones()):
    board.Delete(zone)
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS):
        board.Delete(drawing)

title = board.GetTitleBlock()
title.SetTitle("Pi-sized eight-channel one-side-SMT two-layer pickup AFE")
title.SetRevision("R4-COST-2L-BOTTOM-SMT")
title.SetDate("2026-08-06")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 100.0))
board.GetDesignSettings().SetGridOrigin(mm(100.0, 44.0))

# Raspberry Pi plan-size outline.
x0, y0, x1, y1 = 100.0, 44.0, 185.0, 100.0
for start, end in (
    ((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
    ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)),
):
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
    edge.SetStart(mm(*start))
    edge.SetEnd(mm(*end))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(pcbnew.FromMM(0.05))
    board.Add(edge)

# Official stack holes and edge connectors.
for name, x, y in (
    ("H1.MH", 103.5, 47.5), ("H2.MH", 161.5, 47.5),
    ("H3.MH", 103.5, 96.5), ("H4.MH", 161.5, 96.5),
):
    place(name, x, y)

place("J_PICKUPS", 128.58, 47.4, 270)
place("J_AFE_TO_HAT", 153.0, 61.0, 180, "B")
place("J_CLEAN_OUT", 103.0, 75.0)
place("J_MONO_OUT", 175.0, 95.5)
place("J_PWR", 112.0, 96.0)
place("J_RJ45_BREAKOUT", 181.0, 80.0)

# The sockets now have 14 mm centre spacing.  Both custom-wiring headers are
# horizontal and directly behind their corresponding socket axis.
place("J_MIC1_SOCKET", 185.0, 54.5, 180)
place("J_MIC2_SOCKET", 185.0, 68.5, 180)
place("J_MIC1", 162.0, 54.5, 90)
place("J_MIC2", 162.0, 68.5, 90)
place("JP_MIC1_PIP", 166.0, 48.5)
place("R_MIC1_PIP.R", 170.0, 48.5)
place("JP_MIC2_PIP", 166.0, 61.0)
place("R_MIC2_PIP.R", 170.0, 61.0)

# Only the microphone inputs enter on this PCB now. Keep their shared ESD
# array between the two sockets with the ground pad facing the local plane.
place("D_MIC_ESD", 174.0, 61.0, 90, "B")

# Plug-in-power regulator and local capacitors.
place("U_PIP_LDO", 161.0, 61.0, 90, "B")
place("C_PIP_LDO_IN.C", 159.5, 65.5, 90, "B")
place("C_PIP_LDO_OUT.C", 164.0, 64.0, 90, "B")
place("C_PIP_LDO_BYPASS.C", 161.0, 57.8, 0, "B")
place("TP_PIP_3V3.TP", 164.5, 56.5, 0, "B")

# Two TL074s are centred beneath their four pickup inputs.  With this
# orientation, channels 1/2 and 5/6 use the right side and channels 3/4 and
# 7/8 use the left side, following the physical pickup-header order.
place("U1_TL074.TL074HIDR", 130.0, 66.0, 90)
place("U2_TL074.TL074HIDR", 114.0, 66.0, 90)
place("C5_U1_BYP.C", 136.5, 72.0)
place("C6_U2_BYP.C", 120.0, 72.0)
place("C_VREF_U1_LOCAL.C", 130.0, 72.0, 0, "B")
place("C_VREF_U2_LOCAL.C", 114.0, 72.0, 0, "B")

# Input entry protection is immediately below J9.  The optional RJ45-link
# resistors share the same short pickup-side branch on the reverse side; when
# DNP, the long breakout traces are electrically isolated.
pickup_x = {1: 128.58, 2: 126.04, 3: 123.50, 4: 120.96,
            5: 118.42, 6: 115.88, 7: 113.34, 8: 110.80}
for channel, x in pickup_x.items():
    place(f"CH{channel}.D{channel}_ESD", x, 53.8, 90, "B")
    place(f"CH{channel}.R{channel}_IN_PROTECT.R",
          132.6 - 3.2 * channel, 57.0, 0)

# The optional pickup-breakout links use a separate compact DNP bank.  This
# retains short pickup-side branches without colliding with the protection
# row when every populated part is on B.Cu.
for channel, (x, y) in enumerate(
    ((134.0, 53.2), (138.0, 53.2), (142.0, 53.2),
     (134.0, 56.0), (138.0, 56.0), (142.0, 56.0)),
    start=1,
):
    place(f"R_RJ45_CH{channel}_LINK.R", x, y, 0, "B")

# Sensitive post-coupling input parts are placed just outside their op-amp
# pins.  No high-impedance node crosses the board or the stack connector.
input_parts = {
    1: ((138.0, 66.0), (138.0, 63.0)),
    2: ((136.0, 59.0), (140.5, 62.5)),
    3: ((124.0, 59.0), (129.0, 59.5)),
    4: ((122.0, 64.0), (126.5, 72.5)),
    5: ((120.0, 66.5), (121.5, 69.0)),
    6: ((120.0, 59.0), (121.0, 61.5)),
    7: ((107.5, 59.0), (106.0, 61.5)),
    8: ((105.5, 65.0), (107.5, 69.0)),
}

# Feedback and output-isolation parts hug the relevant output/inverting pins.
feedback = {
    1: (134.8, 69.18, 90), 2: (134.8, 62.82, 90),
    3: (125.2, 62.82, 90), 4: (125.2, 69.18, 90),
    5: (118.8, 69.18, 90), 6: (118.8, 62.82, 90),
    7: (109.2, 62.82, 90), 8: (109.2, 69.18, 90),
}
isolation = {
    1: (139.0, 69.5, 0), 2: (139.0, 56.5, 0),
    3: (132.0, 59.0, 0), 4: (124.0, 72.5, 0),
    5: (120.0, 72.5, 0), 6: (115.0, 59.0, 0),
    7: (103.5, 58.5, 0), 8: (107.5, 72.5, 0),
}

for channel in range(1, 9):
    cap_xy, bias_xy = input_parts[channel]
    place(f"CH{channel}.C{channel}_IN_AC.C", *cap_xy)
    place(f"CH{channel}.R{channel}_BIAS.R", *bias_xy, 90, "B")
    place(f"CH{channel}.R{channel}_FB.R", *feedback[channel], side="B")
    place(f"CH{channel}.R{channel}_OUT_ISO.R", *isolation[channel])

place("CH1.R1_BIAS.R", 138.5, 62.0, 90, "B")
place("CH6.R6_BIAS.R", 121.0, 61.5, 90, "B")
place("CH2.R2_OUT_ISO.R", 140.0, 59.0, 0, "B")
place("CH4.R4_BIAS.R", 126.5, 72.5, 90, "B")
place("CH5.R5_BIAS.R", 121.5, 69.0, 90, "B")
place("CH5.R5_OUT_ISO.R", 122.0, 74.0, 0, "B")
place("CH7.R7_BIAS.R", 106.0, 61.5, 90, "B")
place("CH7.R7_OUT_ISO.R", 103.5, 58.5, 0, "B")

# AC-coupled outputs form a compact, ordered row.  Everything below these
# capacitors is low impedance and may take the longer route to J1/J3.
output_x = {1: 171.0, 2: 164.0, 3: 146.0, 4: 139.0,
            5: 132.0, 6: 125.0, 7: 118.0, 8: 111.0}
for channel, x in output_x.items():
    place(f"CH{channel}.C{channel}_OUT_AC", x, 78.0)
    place(f"CH{channel}.R{channel}_OUT_LINK.R", x, 82.3)
    place(f"CH{channel}.R{channel}_OUT_DISCHARGE.R", x, 85.0, 90, "B")
place("CH2.R2_OUT_DISCHARGE.R", 158.5, 84.5, 90, "B")

# Compact mono summer.  The eight P2 pads face the local sum-node bus beside
# U3; only the low-impedance op-amp-output ends fan out to the channel buffers.
place("U3_MONO_SUM", 145.0, 90.5)
for index, path in enumerate((
    "R_SUM_1.R", "R_SUM_2.R", "R_SUM_3.R", "R_SUM_4.R",
    "R_SUM_5.R", "R_SUM_6.R", "R_SUM_7.R", "R_SUM_8.R",
)):
    column = index // 4
    row = index % 4
    place(path, 134.0 + 3.2 * column, 87.5 + 2.2 * row, side="B")
place("R_SUM_FEEDBACK.R", 140.0, 88.0, 90, "B")
place("R_SUM_PHASE_IN.R", 151.0, 89.0, side="B")
place("R_SUM_PHASE_FB.R", 151.0, 87.0, side="B")
place("C7_U3_BYP.C", 149.0, 85.0)
place("C_VREF_SUM_LOCAL.C", 146.0, 95.0, 0, "B")
place("R_MONO_ISO.R", 151.5, 93.0, side="B")
place("C_MONO_OUT", 164.0, 87.5)
place("R_MONO_DISCHARGE.R", 171.0, 89.0, 90, "B")

# Protected 9 V entry and quiet mid-rail generation occupy the bottom edge.
place("F1_INPUT", 120.0, 96.0)
place("Q1_REVERSE_PROTECT", 125.0, 96.0)
place("C1_INPUT_BULK.C", 130.0, 96.0)
place("C2_INPUT_HF.C", 135.0, 96.0)
place("R_POWER_ENABLE_SERIES.R", 122.0, 92.0, 90, "B")
place("R_POWER_ENABLE_PULLUP.R", 125.0, 92.0, 90, "B")
place("Q2_SOFTWARE_ENABLE", 129.0, 92.0, 90, "B")
place("R_POWER_GPIO_BASE.R", 113.5, 91.0, 90, "B")
place("R_POWER_GPIO_PULLDOWN.R", 117.0, 91.0, 90, "B")
place("R1_VREF_TOP.R", 149.0, 97.0, 90)
place("R2_VREF_BOTTOM.R", 152.0, 97.0, 90)
place("C3_VREF_BULK.C", 155.5, 97.0)
place("C4_VREF_HF.C", 155.5, 93.5, 90, "B")

# Accessible pads; channel pads sit close to the output row and do not create
# stubs on the passive pickup side.
place("TP_9V.TP", 139.5, 98.0)
place("TP_VREF.TP", 159.0, 91.5)
place("TP_GND.TP", 143.0, 97.0)
for channel, x in output_x.items():
    place(f"TP_CH{channel}.TP", x, 74.5, side="B")
place("TP_CH6.TP", 128.5, 74.5, side="B")

place("FID1.FID", 103.0, 55.0)
place("FID2.FID", 174.0, 74.0)
place("FID3.FID", 178.0, 74.0, side="B")

missing = sorted(set(paths) - placed)
if missing:
    raise RuntimeError("unplaced footprints: " + ", ".join(missing))

add_text("PICKUPS 1-8", 109.0, 44.9, 0.8, justify="left")
add_text("MIC1", 176.0, 49.0, 0.8)
add_text("MIC2", 176.0, 63.0, 0.8)
add_text("MIC / PIP / GND", 162.0, 52.2, 0.8)
add_text("MIC / PIP / GND", 162.0, 66.2, 0.8)
add_text("PI-HAT 8x2 AFE - R4 COST 2L", 118.0, 98.6, 0.8,
         justify="left")
add_text("RJ45 LINKS DNP", 176.5, 83.0, 0.8, rotation=90)
add_text("PWR AUTO / GPIO4", 120.0, 89.5, 0.8, justify="left")

# Give channel 6's AC-output discharge resistor a direct bottom-pour ground
# escape. The horizontal orientation prevents its GND pad being fenced into a
# tiny island when the dense two-layer signal field is autorouted.
place("CH6.R6_OUT_DISCHARGE.R", 123.0, 85.0, 0, "B")

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(placed)} AFE footprints on two layers")
