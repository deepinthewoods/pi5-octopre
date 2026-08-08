#!/usr/bin/env python3
"""Deterministically place the cost-reduced four-layer HAT.

Run this immediately after regenerating the KiCad board from HAT.zen.  The
solid outline includes a 5 mm bottom I/O skirt; there is no cooler/ribbon
cutout.  Low-profile codec and slow-control parts use the back side to keep
the codec clock corridor short and the edge connectors accessible.
"""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(4)
# In1 is reserved for the uninterrupted ground reference. In2 carries
# secondary signal/power routing and receives a ground-rich pour after routing.
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
paths = {}
placed = set()
for fp in footprints.values():
    fields = {field.GetName(): field.GetText() for field in fp.GetFields()}
    paths[fields.get("Path", fp.GetReference())] = fp
    fp.Reference().SetLayer(pcbnew.F_Fab if not fp.IsFlipped() else pcbnew.B_Fab)
    fp.Reference().SetVisible(True)
    if fp.GetReference() == "RV1":
        for graphic in fp.GraphicalItems():
            if graphic.GetLayer() == pcbnew.Edge_Cuts:
                graphic.SetLayer(pcbnew.Dwgs_User)


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def find(item):
    fp = paths.get(item, footprints.get(item))
    if fp is None:
        raise RuntimeError(f"missing footprint/path {item}")
    return fp


def place(item, x, y, rotation=0, side="F"):
    fp = find(item)
    fp.SetPosition(mm(x, y))
    fp.SetOrientationDegrees(rotation)
    want_back = side == "B"
    if fp.IsFlipped() != want_back:
        fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rotation)
    placed.add({field.GetName(): field.GetText()
                for field in fp.GetFields()}.get("Path", item))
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


def add_line(start, end):
    item = pcbnew.PCB_SHAPE(board)
    item.SetShape(pcbnew.SHAPE_T_SEGMENT)
    item.SetStart(mm(*start))
    item.SetEnd(mm(*end))
    item.SetLayer(pcbnew.Edge_Cuts)
    item.SetWidth(pcbnew.FromMM(0.1))
    board.Add(item)


def add_arc(start, mid, end):
    item = pcbnew.PCB_SHAPE(board)
    item.SetShape(pcbnew.SHAPE_T_ARC)
    item.SetArcGeometry(mm(*start), mm(*mid), mm(*end))
    item.SetLayer(pcbnew.Edge_Cuts)
    item.SetWidth(pcbnew.FromMM(0.1))
    board.Add(item)


# Metadata and coordinate system use the official HAT template origin.
title = board.GetTitleBlock()
title.SetTitle("Raspberry Pi 5 eight-input / two-output cost-reduced HAT")
title.SetRevision("R4-COST-4L")
title.SetDate("2026-08-06")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 100.0))
board.GetDesignSettings().SetGridOrigin(mm(100.0, 44.0))

# Replace generated geometry with the closed HAT outline plus a 5 mm bottom
# I/O skirt. Reconstructing the arcs avoids stale SWIG ownership pointers
# introduced by duplicating drawings from another board.
if board.Tracks():
    raise RuntimeError("place_hat.py requires a fresh unrouted generated layout")
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS):
        board.Delete(drawing)
for zone in list(board.Zones()):
    board.Delete(zone)

add_arc((100.5, 63.5), (100.146447, 63.353553), (100.0, 63.0))
add_arc((162.0, 44.0), (164.12132, 44.87868), (165.0, 47.0))
add_line((165.0, 102.0), (165.0, 47.0))
add_line((100.0, 47.0), (100.0, 63.0))
add_arc((103.0, 105.0), (100.87868, 104.12132), (100.0, 102.0))
add_line((103.0, 105.0), (162.0, 105.0))
add_line((104.5, 80.5), (100.5, 80.5))
add_arc((100.0, 81.0), (100.146138, 80.646755), (100.499127, 80.500001))
add_arc((165.0, 102.0), (164.12132, 104.12132), (162.0, 105.0))
add_line((105.0, 64.0), (105.0, 80.0))
add_arc((100.0, 47.0), (100.87868, 44.87868), (103.0, 44.0))
add_line((100.0, 81.0), (100.0, 102.0))
add_line((100.5, 63.5), (104.5, 63.5))
add_arc((105.0, 80.0), (104.853553, 80.353553), (104.5, 80.5))
add_arc((104.5, 63.5), (104.853553, 63.646447), (105.0, 64.0))
add_line((162.0, 44.0), (103.0, 44.0))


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


# Do not let the autorouter hide inner tracks through the dense PTH field.
for layer, suffix in ((pcbnew.In2_Cu, "IN2"),):
    add_routing_keepout(
        f"PI_HEADER_{suffix}_ESCAPE_KEEP_OUT", layer,
        ((106.4, 43.65), (158.6, 43.65),
         (158.6, 51.35), (106.4, 51.35)),
    )
    add_routing_keepout(
        f"FOOTSWITCH_{suffix}_ESCAPE_KEEP_OUT", layer,
        ((106.0, 96.2), (127.2, 96.2),
         (127.2, 99.5), (106.0, 99.5)),
    )
# Official connector and M2.5 hole positions.  The stacking socket is fitted
# on the bottom, exactly as in the official HAT template.
place("J_PI", 108.37, 48.77, -90, "B")
place("H1", 103.5, 47.5)
place("H2", 161.5, 47.5)
place("H3", 103.5, 96.5)
place("H4", 161.5, 96.5)

# Edge hardware.  J_AFE is now a top-side male stacking header whose pads are
# exactly coincident with the AFE's underside socket.  Both audio jack noses
# face the short edge opposite the Pi USB/Ethernet connectors; their bodies
# occupy the two solid sections above and below the official access notch.
place("J_AFE", 153.0, 61.0)
place("J_HEADPHONES", 100.0, 56.0)
place("J_HEADPHONES_BREAKOUT", 114.0, 53.5)
place("J_LINE_OUT", 100.0, 88.0)
place("J_LINE_OUT_BREAKOUT", 114.0, 82.5)
place("J_CONTROLS", 160.5, 66.0)

# Three manual-fit interface headers share the bottom edge. The two new 2x6
# headers expose the alternate line inputs and codec outputs without moving
# either function back onto the AFE.
place("J_ALT_LINE", 126.5, 103.0, 90)
place("J_CODEC_LINE_OUTS", 143.5, 103.0, 90)
place("D_ALT_ESD_1", 130.0, 97.0, 90)
place("D_ALT_ESD_2", 136.5, 97.0, 90)

# The footswitch breakout mounts below the HAT and projects beyond the bottom
# edge, so its RJ45 body is outside both the Pi and the full-size AFE above.
# On the flipped socket, -90 degrees keeps pin 1 at the left end of the row.
place("J_FOOTSWITCH_BREAKOUT", 106.0, 103.0, -90, "B")
footswitch = find("J_FOOTSWITCH_BREAKOUT")
for graphic in footswitch.GraphicalItems():
    if graphic.GetLayer() == pcbnew.B_SilkS:
        graphic.SetLayer(pcbnew.B_Fab)
footswitch.SetFPID(pcbnew.LIB_ID())
for index, suffix in enumerate(("GPIO5", "GPIO6", "GPIO12", "GPIO13",
                                "GPIO16", "GPIO17")):
    place(f"R_FOOTSW_{suffix}.R", 109.0 + index * 3.5, 97.5)

# These three edge-mounted footprints contain library silkscreen/board-edge
# suggestions that intentionally project beyond the finished board.  Keep the
# geometry as fabrication reference instead, and treat the placed copies as
# board-local mechanical footprints so library comparison remains meaningful.
for mechanical in ():
    fp = find(mechanical)
    for graphic in fp.GraphicalItems():
        if graphic.GetLayer() == pcbnew.F_SilkS:
            graphic.SetLayer(pcbnew.F_Fab)
    fp.SetFPID(pcbnew.LIB_ID())


def place_codec(channel, cx, cy):
    """Place a codec with HF parts on top and low-profile bulk parts below."""
    prefix = f"CODEC{channel}"
    place(f"{prefix}.U_CODEC{channel}.ES8388", cx, cy)

    # Two matched input poles and deliberate unused-input termination.
    top = {
        f"R{channel}_LIN1.R": (-4.9, -0.2, 0),
        f"R{channel}_RIN1.R": (-4.9, -2.0, 0),
        f"C{channel}_LIN1_RF.C": (-4.9, 1.6, 0),
        f"C{channel}_RIN1_RF.C": (-4.9, 3.4, 0),
        f"C{channel}_DVDD_HF.C": (-1.7, 4.4, 0),
        f"C{channel}_PVDD_HF.C": (1.6, 4.4, 0),
        f"C{channel}_ADCVREF_HF.C": (-1.7, -4.2, 0),
        f"C{channel}_VMID_HF.C": (1.6, -4.2, 0),
        f"C{channel}_AVDD_HF.C": (4.0, -3.3, 90),
        f"C{channel}_VREF.C": (4.1, 0.0, 90),
        f"C{channel}_HPVDD_HF.C": (4.0, 3.3, 90),
    }
    for suffix, (dx, dy, rotation) in top.items():
        place(f"{prefix}.{suffix}", cx + dx, cy + dy, rotation)

    # Bottom-side 0805s are only 0.8 mm high.  They solve the documented HAT
    # density problem without putting ICs or connectors in the cooler volume.
    bottom = {
        f"C{channel}_DVDD_BULK.C": (-3.7, 3.0),
        f"C{channel}_PVDD_BULK.C": (0.0, 3.0),
        f"C{channel}_HPVDD_BULK.C": (3.7, 3.0),
        f"C{channel}_ADCVREF_BULK.C": (-3.7, -3.0),
        f"C{channel}_VMID_BULK.C": (0.0, -3.0),
        f"C{channel}_AVDD_BULK.C": (3.7, -3.0),
        f"R{channel}_LIN2.R": (5.3, -0.8),
        f"R{channel}_RIN2.R": (5.3, 0.8),
        f"C{channel}_LIN2_RF.C": (8.8, -0.8),
        f"C{channel}_RIN2_RF.C": (8.8, 0.8),
    }
    for suffix, (dx, dy) in bottom.items():
        place(f"{prefix}.{suffix}", cx + dx, cy + dy, 0, "B")


# Codec #1 is upper-left so its four raw DAC outputs do not cross the codec
# field before reaching the output coupling capacitors.
codec_centers = {
    1: (120.5, 67.5),
    2: (137.0, 67.5),
    3: (122.7, 82.5),
    4: (137.0, 82.5),
}
for number, center in codec_centers.items():
    place_codec(number, *center)

# Optional LIN1 tuning capacitors are DNP by default.  A compact reverse-side
# service bank keeps them clear of the fitted input resistors and output jacks.
for index, path in enumerate(
    f"CODEC{number}.C{number}_{suffix}_TWEAK.C"
    for number in range(1, 5) for suffix in ("LIN1", "RIN1")
):
    place(path, 107.0 + 4.0 * index, 74.5, side="B")

# The stack-side AC capacitors form an ordered bank beside J_AFE.  The
# sensitive codec-side resistor/RF-cap nodes stay local underneath each QFN.
alt_index = 0
for number in range(1, 5):
    for suffix in ("LIN2", "RIN2"):
        place(f"CODEC{number}.C{number}_{suffix}_AC.C",
              149.0, 61.0 + 2.54 * alt_index)
        alt_index += 1

# These two R2 escape adjustments are part of the routed placement, not
# after-the-fact interactive edits.  They open the BCLK path beside codec 1
# and the via-in-pad VREF approach beside codec 4 respectively.
place("CODEC1.C1_PVDD_BULK.C", 120.8, 70.5, 0, "B")
place("CODEC4.C4_VREF.C", 140.5, 82.5, 90)
# Keep codec 4's alternate-input shunts clear of the control/output corridor.
place("CODEC4.C4_LIN2_RF.C", 142.0, 74.5, 0, "B")
place("CODEC4.C4_RIN2_RF.C", 142.0, 77.5, 0, "B")

# Root control and rail generation occupy the strip below the Pi header.
place("U_HAT_EEPROM.CAT24C32WI-GT3", 118.5, 54.8)
place("C_EEPROM.C", 117.0, 58.0, 0, "B")
place("R_EEPROM_WP.R", 120.2, 58.0, 0, "B")
place("TP_EEPROM_WP.TP", 121.8, 60.5, 0, "B")

place("U_I2C_MUX.TCA9548APWR", 125.5, 54.8, 90)
place("C_MUX_HF.C", 130.0, 53.5, 90)
place("R_MUX_RESET.R", 130.0, 57.0, 90)
place("R_ROOT_SDA_OPTION.R", 122.0, 52.0, 0, "B")
place("R_ROOT_SCL_OPTION.R", 125.5, 52.0, 0, "B")

place("Y1_MCLK.7N12288G33YC", 135.0, 54.5)
place("C_OSC_BYP.C", 135.0, 58.2, 0)
for path, x, y, rot in (
    ("R_MCLK1.R", 140.0, 52.5, 0),
    ("R_MCLK2.R", 143.2, 52.5, 0),
    ("R_MCLK3.R", 140.0, 55.0, 0),
    ("R_MCLK4.R", 143.2, 55.0, 0),
):
    place(path, x, y, rot)

place("F1_PI5V", 152.0, 51.5)
place("U_ANALOG_LDO.LP5907MFX-3_3_NOPB", 159.0, 56.5)
place("C_LDO_IN_HF.C", 156.0, 56.5, 90)
place("C_LDO_IN_BULK.C", 157.0, 53.8, 0, "B")
place("C_LDO_OUT_HF.C", 162.0, 56.5, 90)
place("C_LDO_OUT_BULK.C", 161.0, 53.8, 0, "B")
place("FB1_DIGITAL.FB", 148.0, 53.0)
place("C_DIGITAL_HF.C", 148.0, 55.2)
place("C_DIGITAL_BULK.C", 151.5, 55.2)

# Clock/data source damping stays directly beside the actual source pins.
for path, number in (("R_ADC0.R", 1), ("R_ADC1.R", 2),
                     ("R_ADC2.R", 3), ("R_ADC3.R", 4)):
    cx, cy = codec_centers[number]
    place(path, cx + 5.8, cy + 5.8, 90, "B")
place("R_BCLK_SRC.R", 133.5, 73.6)
place("R_LRCK_SRC.R", 136.7, 73.6)
place("R_DAC0.R", 156.6, 50.3)

# Test access is deliberately at the source-side damping parts.  These pads
# no longer create 25-50 mm unterminated clock stubs across the codec field.
place("TP_MCLK.TP", 136.5, 60.5)
place("TP_BCLK.TP", 133.5, 76.5)
place("TP_LRCK.TP", 136.7, 76.5)

# Branch pull-ups are low-profile bottom parts directly under each codec.
for number, (cx, cy) in codec_centers.items():
    place(f"R_I2C{number - 1}_SCL.R", cx - 1.7, cy + 5.5, 0, "B")
    place(f"R_I2C{number - 1}_SDA.R", cx + 1.7, cy + 5.5, 0, "B")
place("R_I2C2_SCL.R", 120.5, 89.0)
place("R_I2C2_SDA.R", 125.0, 89.0)
place("R_I2C3_SCL.R", 134.5, 89.0)
place("R_I2C3_SDA.R", 139.5, 89.0)
place("R_ADC0.R", 127.0, 71.0, 90, "B")
place("R_ADC1.R", 145.5, 71.0, 90, "B")
place("R_ADC2.R", 125.3, 88.0, 90, "B")
place("R_ADC3.R", 145.0, 83.5, 90)

# Codec #1 output coupling.  The headphone capacitors stand vertically in the
# left access strip between the two jacks.  Large electrolytics stay on top for
# polarity inspection; the small series/discharge parts fit underneath.
place("C_LINE_L", 119.8, 92.5)
place("C_LINE_R", 126.7, 92.5)
place("C_HP_L", 109.0, 66.5, 90)
place("C_HP_R", 109.0, 76.5, 90)
for path, x, y in (
    ("R_HP_L.R", 106.8, 62.0),
    ("R_HP_L_DIS.R", 110.2, 62.0),
    ("R_HP_R.R", 106.8, 81.8),
    ("R_HP_R_DIS.R", 110.2, 81.8),
    ("R_LINE_L.R", 110.0, 91.0),
    ("R_LINE_L_DIS.R", 114.0, 91.0),
    ("R_LINE_R.R", 118.0, 91.0),
    ("R_LINE_R_DIS.R", 122.0, 91.0),
):
    place(path, x, y, 0, "B")

# Accessible production/test pads.  Pads in the central field are on the back;
# the clocks and root I2C pads remain top-accessible at the board perimeter.
test_positions = {
    "TP_3V3_A.TP": (109.5, 95.5, "F"),
    "TP_3V3_D.TP": (113.0, 94.5, "F"),
    "TP_GND.TP": (144.0, 89.0, "F"),
    "TP_ADC0.TP": (115.5, 75.5, "F"),
    "TP_ADC1.TP": (120.0, 75.5, "F"),
    "TP_ADC2.TP": (124.5, 75.5, "F"),
    "TP_ADC3.TP": (129.0, 75.5, "F"),
    "TP_I2C_SDA.TP": (126.0, 60.5, "F"),
    "TP_I2C_SCL.TP": (129.0, 60.5, "F"),
    "TP_I2C0_SDA.TP": (107.0, 78.0, "B"),
    "TP_I2C0_SCL.TP": (110.0, 78.0, "B"),
}
for path, (x, y, side) in test_positions.items():
    place(path, x, y, 0, side)

# One MCU and two slow analog multiplexers form a compact control island below
# the codec bank. The multiplexers sit beside the input filter arrays; the MCU
# stays at the right edge, away from MCLK/BCLK/LRCK and the codec input nodes.
place("FB2_CONTROLS.FB", 156.0, 92.0, 90)
place("C_CONTROL_BULK.C", 156.0, 96.0, 90)
place("U_CONTROL_ADC", 151.0, 84.0, 90)
place("R_CONTROL_ADC_RESET.R", 150.0, 89.5, 90)
place("C_CONTROL_ADC_BYP.C", 156.0, 82.5)
place("U_CONTROL_MUX1", 130.5, 94.0, 90, "B")
place("U_CONTROL_MUX2", 141.5, 94.0, 90, "B")
place("C_CONTROL_MUX1_BYP.C", 123.0, 96.0)
place("C_CONTROL_MUX2_BYP.C", 147.0, 94.0)
place("C_CTRL_1_4_FILTER_ARRAY", 128.0, 88.5, 90, "B")
place("C_CTRL_5_8_FILTER_ARRAY", 132.0, 88.5, 90, "B")
place("C_CTRL_9_12_FILTER_ARRAY", 136.0, 88.5, 90, "B")
place("C_CTRL_13_16_FILTER_ARRAY", 140.0, 88.5, 90, "B")
place("TP_CTRL_ADC_3V3.TP", 151.0, 80.0, 0, "B")
place("TP_CTRL_ADC_GND.TP", 154.0, 80.0, 0, "B")
place("TP_CTRL_ADC_SWIO.TP", 157.0, 80.0, 0, "B")

# Keep the raw codec-output stubs short; only the low-impedance, AC-coupled
# side fans out to the bottom-edge line-output header.
for index, y in enumerate((86.0, 88.4, 90.8, 93.2, 95.6, 98.0), start=3):
    place(f"C_CODEC_LINE_OUT{index}.C", 148.5, y, side="B")
    place(f"R_CODEC_LINE_OUT{index}_ISO.R", 152.0, y, side="B")
    place(f"R_CODEC_LINE_OUT{index}_DIS.R", 155.5, y, side="B")

# A separate ferrite branch prevents codec-1 headphone output current from
# modulating the shared codec analog rail.
place("FB_HEADPHONE.FB", 111.0, 70.5, 90, "B")

place("FID1", 150.0, 57.5)
place("FID2", 104.0, 70.0)
place("FID3", 150.0, 57.5, 0, "B")

# Identification and mandatory user-facing labels.
add_text("AFE STACK", 158.0, 72.5, 0.8, 90)
add_text("HEADPHONES", 105.5, 61.0, 0.8, justify="left")
add_text("LINE OUT", 105.5, 82.0, 0.8, justify="left")
add_text("J2 ALT", 130.5, 90.8, 0.8, justify="left")
add_text("J3 LINE OUT 3-8", 137.0, 91.5, 0.8, justify="left")
add_text("GPIO PIN 1", 108.5, 51.0, 0.8)
add_text("FOOTSW: 3V3  6xGPIO  GND", 118.0, 99.0, 0.8,
         layer=pcbnew.Dwgs_User)
add_text("PI HAT 8x2 AUDIO - R4 COST 4L", 145.0, 54.0, 0.8,
         layer=pcbnew.B_SilkS)

missing = sorted(set(paths) - placed)
if missing:
    raise RuntimeError("unplaced footprints: " + ", ".join(missing))

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(footprints)} HAT footprints on official four-layer mechanics")
