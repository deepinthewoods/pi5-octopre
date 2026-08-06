#!/usr/bin/env python3
"""Deterministically place the four-layer audio HAT on official Pi mechanics.

Run this immediately after regenerating the KiCad board from HAT.zen.  The
script deliberately uses the back side for low-profile codec bulk capacitors
and non-critical passives; this is the documented density exception required
to keep all tall parts above the Raspberry Pi 5 cooler envelope.
"""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(4)
# Reserve In1 exclusively for the continuous ground plane.  In2 remains a
# routable power-distribution layer, with ground fill added after routing.
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
paths = {}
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
title.SetTitle("Raspberry Pi 5 eight-input / two-output audio HAT")
title.SetRevision("R2")
title.SetDate("2026-08-05")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 44.0))
board.GetDesignSettings().SetGridOrigin(mm(100.0, 44.0))

# Replace generated geometry with the exact closed Edge.Cuts geometry from
# KiCad's RaspberryPi-HAT template.  Reconstructing the arcs avoids stale SWIG
# ownership pointers introduced by duplicating drawings from another board.
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS):
        board.Remove(drawing)
if board.GetTracks():
    raise RuntimeError("place_hat.py requires a fresh unrouted generated layout")
for zone in list(board.Zones()):
    board.Remove(zone)

add_arc((100.5, 63.5), (100.146447, 63.353553), (100.0, 63.0))
add_arc((162.0, 44.0), (164.12132, 44.87868), (165.0, 47.0))
add_line((165.0, 97.0), (165.0, 47.0))
add_line((100.0, 47.0), (100.0, 63.0))
add_line((146.0, 81.0), (146.0, 96.0))
add_line((144.0, 96.0), (144.0, 81.0))
add_arc((103.0, 100.0), (100.87868, 99.12132), (100.0, 97.0))
add_line((103.0, 100.0), (162.0, 100.0))
add_line((104.5, 80.5), (100.5, 80.5))
add_arc((144.0, 81.0), (145.0, 80.0), (146.0, 81.0))
add_arc((100.0, 81.0), (100.146138, 80.646755), (100.499127, 80.500001))
add_arc((165.0, 97.0), (164.12132, 99.12132), (162.0, 100.0))
add_line((105.0, 64.0), (105.0, 80.0))
add_arc((100.0, 47.0), (100.87868, 44.87868), (103.0, 44.0))
add_arc((146.0, 96.0), (145.0, 97.0), (144.0, 96.0))
add_line((100.0, 81.0), (100.0, 97.0))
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


# Do not let the autorouter hide In2 tracks through the dense PTH header field.
add_routing_keepout(
    "PI_HEADER_IN2_ESCAPE_KEEP_OUT", pcbnew.In2_Cu,
    ((106.4, 43.65), (158.6, 43.65), (158.6, 51.35), (106.4, 51.35)),
)
# Maintain at least 0.35 mm copper clearance around the official cooler-access
# slot on every routable layer (the router otherwise applies only net clearance).
for layer, suffix in ((pcbnew.F_Cu, "F"), (pcbnew.In2_Cu, "IN2"),
                      (pcbnew.B_Cu, "B")):
    add_routing_keepout(
        f"COOLER_SLOT_{suffix}_KEEP_OUT", layer,
        ((143.55, 79.55), (146.45, 79.55),
         (146.45, 97.45), (143.55, 97.45)),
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
place("J_HEADPHONES", 102.5, 56.0, 90)
place("J_LINE_OUT", 102.5, 88.0, 90)
place("RV_HEADPHONE", 136.0, 95.0, 90)

# The footswitch breakout mounts below the HAT and projects beyond the bottom
# edge, so its RJ45 body is outside both the Pi and the full-size AFE above.
# On the flipped socket, -90 degrees keeps pin 1 at the left end of the row.
place("J_FOOTSWITCH_BREAKOUT", 108.0, 98.0, -90, "B")
footswitch = find("J_FOOTSWITCH_BREAKOUT")
for graphic in footswitch.GraphicalItems():
    if graphic.GetLayer() == pcbnew.B_SilkS:
        graphic.SetLayer(pcbnew.B_Fab)
footswitch.SetFPID(pcbnew.LIB_ID())
for index, suffix in enumerate(("GPIO5", "GPIO6", "GPIO12", "GPIO13",
                                "GPIO16", "GPIO17")):
    place(f"R_FOOTSW_{suffix}.R", 109.5 + index * 3.5, 94.0, 0, "B")

# These three edge-mounted footprints contain library silkscreen/board-edge
# suggestions that intentionally project beyond the finished board.  Keep the
# geometry as fabrication reference instead, and treat the placed copies as
# board-local mechanical footprints so library comparison remains meaningful.
for mechanical in ("J_HEADPHONES", "J_LINE_OUT", "RV_HEADPHONE"):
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
        f"C{channel}_LIN1_TWEAK.C": (-5.3, 0.8),
        f"C{channel}_RIN1_TWEAK.C": (-5.3, -0.8),
        f"R{channel}_LIN2_DISABLE.R": (5.3, -0.8),
        f"R{channel}_RIN2_DISABLE.R": (5.3, 0.8),
    }
    for suffix, (dx, dy) in bottom.items():
        place(f"{prefix}.{suffix}", cx + dx, cy + dy, 0, "B")


# Codec #1 is upper-right to keep its DAC outputs beside the output stage.
codec_centers = {
    1: (137.0, 67.5),
    2: (120.5, 67.5),
    3: (122.7, 82.5),
    4: (137.0, 82.5),
}
for number, center in codec_centers.items():
    place_codec(number, *center)

# These two R2 escape adjustments are part of the routed placement, not
# after-the-fact interactive edits.  They open the BCLK path beside codec 1
# and the via-in-pad VREF approach beside codec 4 respectively.
place("CODEC1.C1_PVDD_BULK.C", 137.3, 70.5, 0, "B")
place("CODEC4.C4_VREF.C", 140.5, 82.5, 90)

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

place("F1_PI5V", 157.5, 52.8)
place("U_ANALOG_LDO.LP5907MFX-3_3_NOPB", 159.0, 56.5)
place("C_LDO_IN_HF.C", 154.3, 55.5, 90)
place("C_LDO_IN_BULK.C", 155.0, 58.0, 0)
place("C_LDO_OUT_HF.C", 162.0, 55.2, 90)
place("C_LDO_OUT_BULK.C", 163.0, 57.8, 0)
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
place("R_DAC0.R", 139.9, 73.6)

# Branch pull-ups are low-profile bottom parts directly under each codec.
for number, (cx, cy) in codec_centers.items():
    place(f"R_I2C{number - 1}_SCL.R", cx - 1.7, cy + 5.5, 0, "B")
    place(f"R_I2C{number - 1}_SDA.R", cx + 1.7, cy + 5.5, 0, "B")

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
    "TP_GND.TP": (129.5, 97.0, "F"),
    "TP_ADC0.TP": (115.5, 75.5, "F"),
    "TP_ADC1.TP": (120.0, 75.5, "F"),
    "TP_ADC2.TP": (124.5, 75.5, "F"),
    "TP_ADC3.TP": (129.0, 75.5, "F"),
    "TP_BCLK.TP": (148.5, 97.5, "F"),
    "TP_LRCK.TP": (152.5, 97.5, "F"),
    "TP_MCLK.TP": (156.5, 97.5, "F"),
    "TP_I2C_SDA.TP": (148.5, 88.5, "B"),
    "TP_I2C_SCL.TP": (152.5, 88.5, "B"),
    "TP_I2C0_SDA.TP": (148.5, 92.0, "B"),
    "TP_I2C0_SCL.TP": (152.5, 92.0, "B"),
}
for path, (x, y, side) in test_positions.items():
    place(path, x, y, 0, side)

place("FID1", 163.0, 89.0)
place("FID2", 149.0, 59.0)
place("FID3", 163.0, 92.0, 0, "B")

# Identification and mandatory user-facing labels.
add_text("AFE STACK", 163.0, 72.5, 0.8, 90)
add_text("HEADPHONES", 105.5, 61.0, 0.8, justify="left")
add_text("LINE OUT", 105.5, 82.0, 0.8, justify="left")
add_text("GPIO PIN 1", 108.5, 51.0, 0.8)
add_text("FOOTSW: 3V3  6xGPIO  GND", 118.0, 99.0, 0.8,
         layer=pcbnew.Dwgs_User)
add_text("PI HAT 8x2 AUDIO - R2", 145.0, 54.0, 0.8,
         layer=pcbnew.B_SilkS)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(footprints)} HAT footprints on official four-layer mechanics")
