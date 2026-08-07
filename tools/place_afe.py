#!/usr/bin/env python3
"""Deterministically place the low-noise R4 AFE on a four-layer stack.

The placement is organised around the actual TL074 pinout: the two quad
buffers sit directly below their four pickup inputs, feedback and isolation
parts stay at the op-amp pins, and the mono summing-node parts form a compact
bank beside U3.  The two CTIA sockets are spaced 14 mm apart and each
MIC/PIP/GND breakout is directly behind, and aligned with, its socket.
"""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
if board is None:
    raise RuntimeError(f"failed to load {BOARD_PATH}")

board.SetCopperLayerCount(4)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)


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
    want_back = side == "B"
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


if board.GetTracks():
    raise RuntimeError("place_afe.py requires a fresh unrouted generated layout")
for zone in list(board.Zones()):
    board.Remove(zone)
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS):
        board.Remove(drawing)

title = board.GetTitleBlock()
title.SetTitle("Pi-sized eight-channel low-noise pickup AFE")
title.SetRevision("R4")
title.SetDate("2026-08-06")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 44.0))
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
place("J_ALT_LINE", 146.7, 47.4, 270)
place("J_AFE_TO_HAT", 153.0, 61.0, 180, "B")
place("J_CLEAN_OUT", 103.0, 75.0)
place("J_MONO_OUT", 175.0, 95.5)
place("J_PWR", 112.0, 96.0)
place("J_RJ45_BREAKOUT", 181.0, 80.0)

# Freerouting does not reliably model the inner annuli of this long PTH stack
# connector.  Keep In2 copper out of the field so every stack escape changes
# layer before entering it; In1 remains the uninterrupted ground plane.
add_routing_keepout(
    "AFE_STACK_IN2_ESCAPE_KEEP_OUT", pcbnew.In2_Cu,
    ((149.4, 46.8), (156.7, 46.8), (156.7, 86.0), (149.4, 86.0)),
)

# The sockets now have 14 mm centre spacing.  Both custom-wiring headers are
# horizontal and directly behind their corresponding socket axis.
place("J_MIC1_SOCKET", 185.0, 54.5, 180)
place("J_MIC2_SOCKET", 185.0, 68.5, 180)
place("J_MIC1", 162.0, 54.5, 90)
place("J_MIC2", 162.0, 68.5, 90)
place("JP_MIC1_PIP", 166.0, 48.5)
place("R_MIC1_PIP.R", 170.0, 48.5)
place("JP_MIC2_PIP", 166.0, 62.5)
place("R_MIC2_PIP.R", 170.0, 62.5)

# Alternate-input clamps are kept at the edge-entry region.  D10 sits between
# the two microphone sockets; its ground pad receives a direct plane via when
# the routing is prepared.
place("D_ALT_ESD_1", 141.0, 54.0, 90, "B")
place("D_ALT_ESD_2", 174.0, 61.0, 90, "B")

# Plug-in-power regulator and local capacitors.
place("U_PIP_LDO", 161.0, 61.0, 90, "B")
place("C_PIP_LDO_IN.C", 159.5, 65.5, 90, "B")
place("C_PIP_LDO_OUT.C", 164.0, 64.0, 90, "B")
place("C_PIP_LDO_BYPASS.C", 161.0, 57.8, 0, "B")
place("TP_PIP_3V3.TP", 164.5, 59.5, 0, "B")

# Two TL074s are centred beneath their four pickup inputs.  With this
# orientation, channels 1/2 and 5/6 use the right side and channels 3/4 and
# 7/8 use the left side, following the physical pickup-header order.
place("U1_TL074.TL074HIDR", 130.0, 66.0, 90)
place("U2_TL074.TL074HIDR", 114.0, 66.0, 90)
place("C5_U1_BYP.C", 135.0, 70.8)
place("C6_U2_BYP.C", 119.0, 70.8)
place("C_VREF_U1_LOCAL.C", 130.0, 72.0, 0, "B")
place("C_VREF_U2_LOCAL.C", 114.0, 72.0, 0, "B")

# Input entry protection is immediately below J9.  The optional RJ45-link
# resistors share the same short pickup-side branch on the reverse side; when
# DNP, the long breakout traces are electrically isolated.
pickup_x = {1: 128.58, 2: 126.04, 3: 123.50, 4: 120.96,
            5: 118.42, 6: 115.88, 7: 113.34, 8: 110.80}
for channel, x in pickup_x.items():
    place(f"CH{channel}.D{channel}_ESD", x, 53.8, 90, "B")
    place(f"CH{channel}.R{channel}_IN_PROTECT.R", x, 56.0, 90)
    if channel <= 6:
        place(f"R_RJ45_CH{channel}_LINK.R", x, 57.0, 90, "B")

# Sensitive post-coupling input parts are placed just outside their op-amp
# pins.  No high-impedance node crosses the board or the stack connector.
input_parts = {
    1: ((136.0, 65.0), (138.0, 63.0)),
    2: ((136.0, 59.0), (136.0, 62.0)),
    3: ((124.0, 59.0), (129.0, 61.0)),
    4: ((124.0, 65.0), (124.0, 69.0)),
    5: ((120.0, 65.0), (120.0, 69.0)),
    6: ((120.0, 59.0), (115.0, 61.0)),
    7: ((107.5, 59.0), (108.0, 61.5)),
    8: ((107.5, 65.0), (107.5, 69.0)),
}

# Feedback and output-isolation parts hug the relevant output/inverting pins.
feedback = {
    1: (134.4, 69.18, 90), 2: (134.4, 62.82, 90),
    3: (125.6, 62.82, 90), 4: (125.6, 69.18, 90),
    5: (118.4, 69.18, 90), 6: (118.4, 62.82, 90),
    7: (109.6, 62.82, 90), 8: (109.6, 69.18, 90),
}
isolation = {
    1: (139.0, 69.5, 0), 2: (139.0, 56.5, 0),
    3: (128.5, 59.0, 0), 4: (124.0, 72.5, 0),
    5: (120.0, 72.5, 0), 6: (115.0, 59.0, 0),
    7: (107.5, 56.5, 0), 8: (107.5, 72.5, 0),
}

for channel in range(1, 9):
    cap_xy, bias_xy = input_parts[channel]
    place(f"CH{channel}.C{channel}_IN_AC.C", *cap_xy)
    place(f"CH{channel}.R{channel}_BIAS.R", *bias_xy, 90, "B")
    place(f"CH{channel}.R{channel}_FB.R", *feedback[channel], side="B")
    place(f"CH{channel}.R{channel}_OUT_ISO.R", *isolation[channel])

# AC-coupled outputs form a compact, ordered row.  Everything below these
# capacitors is low impedance and may take the longer route to J1/J3.
output_x = {1: 171.0, 2: 164.0, 3: 146.0, 4: 139.0,
            5: 132.0, 6: 125.0, 7: 118.0, 8: 111.0}
for channel, x in output_x.items():
    place(f"CH{channel}.C{channel}_OUT_AC", x, 78.0)
    place(f"CH{channel}.R{channel}_OUT_LINK.R", x, 82.3)
    place(f"CH{channel}.R{channel}_OUT_DISCHARGE.R", x, 85.0, 90, "B")

# Compact mono summer.  The eight P2 pads face the local sum-node bus beside
# U3; only the low-impedance op-amp-output ends fan out to the channel buffers.
place("U3_MONO_SUM", 145.0, 90.5)
for index, path in enumerate((
    "R_SUM_1.R", "R_SUM_2.R", "R_SUM_3.R", "R_SUM_4.R",
    "R_SUM_5.R", "R_SUM_6.R", "R_SUM_7.R", "R_SUM_8.R",
)):
    column = index // 4
    row = index % 4
    place(path, 134.0 + 3.2 * column, 88.0 + 2.4 * row, side="B")
place("R_SUM_FEEDBACK.R", 140.0, 88.0, 90, "B")
place("R_SUM_PHASE_IN.R", 150.0, 92.5, side="B")
place("R_SUM_PHASE_FB.R", 150.0, 88.5, side="B")
place("C7_U3_BYP.C", 145.0, 86.5)
place("C_VREF_SUM_LOCAL.C", 145.0, 95.0, 0, "B")
place("R_MONO_ISO.R", 153.5, 90.5, side="B")
place("C_MONO_OUT", 164.0, 87.5)
place("R_MONO_DISCHARGE.R", 171.0, 89.0, 90, "B")

# Protected 9 V entry and quiet mid-rail generation occupy the bottom edge.
place("F1_INPUT", 120.0, 96.0)
place("Q1_REVERSE_PROTECT.M", 125.0, 96.0)
place("C1_INPUT_BULK.C", 130.0, 96.0)
place("C2_INPUT_HF.C", 135.0, 96.0)
place("R1_VREF_TOP.R", 149.0, 97.0, 90)
place("R2_VREF_BOTTOM.R", 152.0, 97.0, 90)
place("C3_VREF_BULK.C", 155.5, 97.0)
place("C4_VREF_HF.C", 155.5, 93.5, 90, "B")

# Accessible pads; channel pads sit close to the output row and do not create
# stubs on the passive pickup side.
place("TP_9V.TP", 145.5, 96.5)
place("TP_VREF.TP", 159.0, 91.5)
place("TP_GND.TP", 143.0, 97.0)
for channel, x in output_x.items():
    place(f"TP_CH{channel}.TP", x, 74.5, side="B")

place("FID1.FID", 103.0, 55.0)
place("FID2.FID", 174.0, 74.0)
place("FID3.FID", 178.0, 74.0, side="B")

missing = sorted(set(paths) - placed)
if missing:
    raise RuntimeError("unplaced footprints: " + ", ".join(missing))

add_text("PICKUPS 1-8", 109.0, 44.9, 0.8, justify="left")
add_text("ALT LINE 1-6", 133.5, 44.9, 0.8, justify="left")
add_text("MIC1", 176.0, 49.0, 0.8)
add_text("MIC2", 176.0, 63.0, 0.8)
add_text("MIC / PIP / GND", 162.0, 52.2, 0.8)
add_text("MIC / PIP / GND", 162.0, 66.2, 0.8)
add_text("PI-HAT 8x2 AFE - R4 LOW-NOISE", 118.0, 98.6, 0.8,
         justify="left")
add_text("RJ45 LINKS DNP", 176.5, 83.0, 0.8, rotation=90)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(placed)} AFE footprints on four layers")
