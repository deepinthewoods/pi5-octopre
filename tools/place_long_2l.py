#!/usr/bin/env python3
"""Place and document the 190 x 65 mm side-mounted R4 carrier."""

from itertools import combinations
from pathlib import Path
import math
import sys
import zlib

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
HAT_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
AFE_PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
X0, X1, Y0, Y1, BREAK_X = 100.0, 290.0, 100.0, 165.0, 185.0


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def path_map(source):
    return {fields(fp).get("Path", fp.GetReference()): fp
            for fp in source.GetFootprints()}


board = pcbnew.LoadBoard(str(BOARD_PATH))
hat = pcbnew.LoadBoard(str(HAT_PATH))
afe = pcbnew.LoadBoard(str(AFE_PATH))
if None in (board, hat, afe):
    raise RuntimeError("failed to load long-board or source layouts")
board.SetCopperLayerCount(2)
for footprint in list(board.GetFootprints()):
    if footprint.GetReference().startswith("MB"):
        board.Delete(footprint)
    # Remove the obsolete board-only trial jumper now that the crossover is
    # generated from Zener as R_LRCK_U6_JUMPER.R.
    elif (footprint.GetValue() == "0R LRCK JUMPER"
          and not fields(footprint).get("Path")):
        board.Delete(footprint)
integrated = path_map(board)
hat_paths = path_map(hat)
afe_paths = path_map(afe)
placed = set()


def source_pose(fp):
    p = fp.GetPosition()
    return p.x / 1e6, p.y / 1e6, fp.GetOrientationDegrees()


def put(fp, x, y, rotation, *, force_back=None):
    fp.SetPosition(mm(x, y))
    smd = bool(fp.GetAttributes() & pcbnew.FP_SMD)
    back = smd if force_back is None else force_back
    if back != fp.IsFlipped():
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation % 360)
    fp.Reference().SetLayer(pcbnew.B_Fab if back else pcbnew.F_Fab)
    fp.Reference().SetVisible(True)


def place(path, x, y, rotation=0, *, force_back=None):
    fp = integrated.get(path)
    if fp is None:
        raise RuntimeError(f"missing generated footprint path {path}")
    put(fp, x, y, rotation, force_back=force_back)
    placed.add(path)
    return fp


def afe_transform(x, y, rotation):
    # The verified AFE placement is retained in the left 85 mm.  Moving it
    # down by 60 mm gives 4.5 mm of extra vertical packing room.
    return x, y + 60.0, rotation


def hat_transform(x, y, rotation):
    # Retain the original HAT's 65 mm horizontal pitch inside the shortened
    # main section.  The last 11 mm remains reserved for the Pi overlap strip
    # and bottom socket; the local repacker resolves front/back consolidation.
    return 198.0 + (x - 100.0), y + 60.0, rotation


if board.Tracks():
    existing = list(board.Tracks())
    # Allow an idempotent rerun only at the placement checkpoint, where the
    # sole copper is the twenty generated break bridges.
    if "--reset-routing" not in sys.argv and (len(existing) != 20 or any(
            abs(item.GetStart().x / 1e6 - BREAK_X) > 4.1
            or abs(item.GetEnd().x / 1e6 - BREAK_X) > 4.1
            for item in existing if isinstance(item, pcbnew.PCB_TRACK))):
        raise RuntimeError("refusing to overwrite a routed long-board layout")
    for item in existing:
        board.Delete(item)
for zone in list(board.Zones()):
    board.Delete(zone)
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (
            pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS,
            pcbnew.Dwgs_User, pcbnew.Cmts_User):
        board.Delete(drawing)

# Reuse the complete R4 functional grouping.  The removed old AFE connector
# has no generated footprint; every other electrical part is placed.
for path, fp in hat_paths.items():
    if path == "J_AFE" or path not in integrated:
        continue
    place(path, *hat_transform(*source_pose(fp)))
for path, fp in afe_paths.items():
    target = f"AFE_{path}"
    if target in integrated:
        place(target, *afe_transform(*source_pose(fp)))

# These two switch-control resistors are new to the long-board variant, so
# they have no source-board pose to inherit.  Seed them beside the existing
# reverse-protection PFET; the normal repacker may make a small local move.
place("AFE_R_POWER_ENABLE_SERIES.R", 128.0, 156.0, 0)
place("AFE_R_POWER_ENABLE_PULLUP.R", 131.0, 156.0, 0)
place("AFE_R_POWER_GPIO_BASE.R", 131.5, 157.0, 0)
place("AFE_R_POWER_GPIO_PULLDOWN.R", 134.0, 159.0, 0)
place("AFE_Q2_SOFTWARE_ENABLE", 131.5, 153.0, 0)

# These six optional line-output channels exist only on the long variant and
# therefore have no source-board poses.  Seed them by their codecs; the
# affinity packer keeps each polarized capacitor at its source and moves the
# small isolation/discharge pair toward the output header.
for index, x, y in (
    (3, 238.0, 130.0), (4, 238.0, 136.0),
    (5, 201.0, 156.0), (6, 207.0, 156.0),
    (7, 238.0, 148.0), (8, 238.0, 154.0),
):
    place(f"C_CODEC_LINE_OUT{index}.C", x, y, 0)
    place(f"R_CODEC_LINE_OUT{index}_ISO.R", x + 2.8, y, 0)
    place(f"R_CODEC_LINE_OUT{index}_DIS.R", x + 2.8, y + 1.8, 0)

# Vertical bottom-side Pi socket.  The outer SMD lands finish 0.25 mm from the
# routed edge.  Its body is 2.56 mm inboard and the Pi extends to the right.
place("J_PI", 284.70, 132.50, 90, force_back=True)

# Pi holes beside the GPIO edge plus four hinge-reflected standoff pairs.  All
# use the Pi's 58 mm vertical spacing.  Folding about x=185 maps x=173 to 197
# and x=128 to 242, providing four stable folded-assembly standoffs while
# leaving the shortened right edge free for the Pi and RJ45 daughterboard.
for path, x, y in (
    ("H1.MH", 284.70, 161.50),
    ("H2.MH", 284.70, 103.50),
    ("H3.MH", 173.00, 103.50),
    ("H4.MH", 173.00, 161.50),
    ("H_STACK_MAIN.MH", 197.00, 103.50),
    ("H_STACK_MAIN_2.MH", 197.00, 161.50),
    ("H_AFE_FAR_1.MH", 128.00, 103.50),
    ("H_AFE_FAR_2.MH", 128.00, 161.50),
    ("H_MAIN_FAR_1.MH", 242.00, 103.50),
    ("H_MAIN_FAR_2.MH", 242.00, 161.50),
):
    place(path, x, y, 0, force_back=False)

# Hinge-fold 1x20 links.  A single pad column needs no mirrored footprint:
# reflection about x=185 maps x=181 directly onto x=189, pin N to pin N.
place("J_AFE_LINK_AFE", 181.00, 107.00, 0, force_back=False)
place("J_AFE_LINK_MAIN", 189.00, 107.00, 0, force_back=False)

# Long-edge interfaces.  All are manual-fit THT parts; their adjacent SMD
# protection or source components remain on the bottom.
edge_poses = {
    "AFE_J_PICKUPS": (103.0, 116.0, 0),
    "AFE_J_RJ45_BREAKOUT": (132.0, 116.0, 0),
    "AFE_J_MIC1_SOCKET": (144.0, 115.7, 90),
    "AFE_J_MIC2_SOCKET": (160.0, 115.7, 90),
    # The two three-pin microphone headers form one continuous 1x6-pitch row
    # centred across the two sockets.
    "AFE_J_MIC1": (145.65, 121.2, 90),
    "AFE_J_MIC2": (153.27, 121.2, 90),
    "AFE_J_CLEAN_OUT": (120.0, 160.5, -90),
    "AFE_J_MONO_OUT": (153.0, 159.2, 0),
    "AFE_J_PWR": (144.0, 160.0, 0),
    "J_HEADPHONES": (210.0, 112.6, 90),
    "J_LINE_OUT": (225.0, 112.6, 90),
    # Likewise, J16/J18 form a continuous 1x6-pitch row centred across their
    # headphone and line-output sockets and tucked immediately below them.
    "J_HEADPHONES_BREAKOUT": (211.15, 118.1, 90),
    "J_LINE_OUT_BREAKOUT": (218.77, 118.1, 90),
    "J_CONTROLS": (276.8, 103.0, -90),
    "J_FOOTSWITCH_BREAKOUT": (259.0, 137.5, 90),
    # The x=242 mounting column separates these bottom-edge headers from the
    # footswitch daughterboard projection at the right.
    "J_ALT_LINE": (202.5, 162.0, 90),
    "J_CODEC_LINE_OUTS": (220.0, 162.0, 90),
}
for path, pose in edge_poses.items():
    place(path, *pose)

# J3/J5 and J16/J18 are deliberately butted together at exact 2.54 mm pitch
# so each pair can accept one unbroken strip of header.  Their library
# courtyard and body-outline rectangles describe each half independently and
# therefore overlap at the join.  Remove only those documentation primitives;
# the pads, fabrication outlines, references, and explicit connector labels
# remain intact.
continuous_header_paths = ("AFE_J_MIC1", "AFE_J_MIC2",
                           "J_HEADPHONES_BREAKOUT", "J_LINE_OUT_BREAKOUT")
# Snapshot every SWIG proxy before removing anything: mutating one footprint
# invalidates the temporary linked-list proxy returned for the next footprint
# in some KiCad 9 builds.
continuous_header_items = {
    path: [item for item in integrated[path].GraphicalItems()]
    for path in continuous_header_paths
}
# Snapshot the remaining connector silk before the first footprint mutation
# for the same KiCad SWIG lifetime reason.
connector_silk_items = {
    path: [item for item in fp.GraphicalItems()
           if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]
    for path, fp in integrated.items()
    if fp.GetReference().startswith(("J", "JP"))
    and path not in continuous_header_paths
}
for path in continuous_header_paths:
    fp = integrated[path]
    for item in continuous_header_items[path]:
        if item.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd,
                               pcbnew.F_SilkS, pcbnew.B_SilkS):
            fp.Remove(item)
    # This is now a board-local continuous-strip landing, not an unmodified
    # copy of the library half-header.
    fp.SetFPID(pcbnew.LIB_ID())

# Connector library outlines consume the same top-side space needed for clear
# functional wiring labels.  The fabrication outlines and pads carry the
# mechanical definition, so suppress connector body ink and use the explicit
# labels below as the board's assembly-facing legend.
for path, graphical_items in connector_silk_items.items():
    fp = integrated[path]
    if graphical_items:
        for item in graphical_items:
            fp.Remove(item)
        fp.SetFPID(pcbnew.LIB_ID())

# Freeze the electrically important IC floorplan before packing passives.  The
# codecs form a compact 2x2 bank beside the AFE, the oscillator is above that
# bank, the control ADCs sit below their top-edge connector, and the I2C mux is
# central to its consumers.  AFE amplifiers remain between the pickup inputs
# and break while microphone, mono, and power devices stay toward the bottom.
critical_ic_poses = {
    "AFE_U1_TL074.TL074HIDR": (124.5, 120.0, 90),
    "AFE_U2_TL074.TL074HIDR": (124.5, 134.05, 90),
    "AFE_U3_MONO_SUM": (160.0, 150.5, 0),
    "AFE_U_PIP_LDO": (163.0, 123.0, 90),
    "AFE_F1_INPUT": (139.5, 153.5, 0),
    "AFE_Q1_REVERSE_PROTECT": (145.0, 153.5, 0),
    "AFE_Q2_SOFTWARE_ENABLE": (131.5, 153.0, 0),
    # Shift the whole codec bank upward by 2 mm.  This leaves a genuine
    # passive/routing apron above the two new bottom-edge 2x6 headers instead
    # of forcing codec 3/4 input networks into the connector courtyards.
    "CODEC1.U_CODEC1.ES8388": (207.5, 124.0, 0),
    "CODEC2.U_CODEC2.ES8388": (229.5, 124.0, 0),
    "CODEC3.U_CODEC3.ES8388": (207.5, 146.5, 0),
    "CODEC4.U_CODEC4.ES8388": (229.5, 146.5, 0),
    "Y1_MCLK.7N12288G33YC": (233.0, 114.5, 0),
    # Rotate the two control ADCs directly beneath their respective halves of
    # J14.  ADC1 serves controls 1-8 at the right of the header; ADC2 serves
    # controls 9-16 at the left.  This replaces sixteen long analog fanouts
    # with short drops and frees the mid-board clock/I2S corridor.
    "U_CONTROL_ADC1": (270.4, 113.0, 90),
    "U_CONTROL_ADC2": (260.3, 113.0, 90),
    "U_I2C_MUX.TCA9548APWR": (255.0, 146.0, 90),
    # Keep the LDO beside the Pi power entry while clearing relocated ADC1.
    "U_ANALOG_LDO.LP5907MFX-3_3_NOPB": (276.6, 116.0, 0),
    "U_HAT_EEPROM.CAT24C32WI-GT3": (273.0, 128.0, 0),
}
for path, pose in critical_ic_poses.items():
    place(path, *pose)

# Eight ordered pickup-entry lanes.  Each row runs connector -> ESD shunt ->
# series protection -> AC coupling -> op-amp.  A 2.9 mm row pitch retains the
# normal 0.8 mm courtyard gap while keeping every raw pickup stub short.
critical_chain_poses = {}
for channel in range(1, 9):
    y = 115.5 + (channel - 1) * 2.9
    critical_chain_poses[f"AFE_CH{channel}.D{channel}_ESD"] = (109.85, y, 0)
    critical_chain_poses[f"AFE_CH{channel}.R{channel}_IN_PROTECT.R"] = (113.82, y, 0)
    critical_chain_poses[f"AFE_CH{channel}.C{channel}_IN_AC.C"] = (118.0, y, 0)
# Channel 1's lower-side feedback loop uses the deliberate gap between the
# two TL074s; otherwise the one-sided courtyard packing pushes it far away.
critical_chain_poses["AFE_CH1.R1_FB.R"] = (127.8, 127.2, 90)
critical_chain_poses["D_ALT_ESD_1"] = (204.0, 155.0, 0)
critical_chain_poses["D_ALT_ESD_2"] = (210.0, 155.0, 0)
critical_chain_poses["AFE_D_ALT_ESD_MIC"] = (153.0, 126.0, 0)
# Four adjacent pogo pads provide a compact production programming fixture
# for the two control-ADC MCUs.  They sit below the ADC bank, outside the
# clock/I2S corridor and away from the Pi projection.
critical_chain_poses["TP_CTRL_ADC_3V3.TP"] = (248.0, 121.0, 0)
critical_chain_poses["TP_CTRL_ADC_GND.TP"] = (251.6, 121.0, 0)
critical_chain_poses["TP_CTRL_ADC1_SWIO.TP"] = (255.2, 121.0, 0)
critical_chain_poses["TP_CTRL_ADC2_SWIO.TP"] = (258.8, 121.0, 0)
critical_chain_poses["R_U_CONTROL_ADC2_RESET.R"] = (263.8, 120.0, 0)
critical_chain_poses["R_U_CONTROL_ADC1_RESET.R"] = (270.4, 120.0, 0)
# A real 0603 zero-ohm link provides codec 2's LRCK crossover.  This pose was
# verified in the completed signal-route checkpoint and is held fixed so the
# regenerated source reproduces that topology.
critical_chain_poses["R_LRCK_U6_JUMPER.R"] = (233.35, 123.35, 90)
for path, pose in critical_chain_poses.items():
    place(path, *pose)

def box(fp):
    bounds = fp.GetBoundingBox(False, False)
    return (bounds.GetX() / 1e6, bounds.GetY() / 1e6,
            bounds.GetRight() / 1e6, bounds.GetBottom() / 1e6)


def overlap(a, b, gap=0.80):
    return (a[0] < b[2] + gap and a[2] + gap > b[0]
            and a[1] < b[3] + gap and a[3] + gap > b[1])


def in_region(candidate, path):
    if candidate[1] < Y0 + 0.8 or candidate[3] > Y1 - 0.8:
        return False
    if path.startswith("AFE_"):
        inside = candidate[0] >= X0 + 0.8 and candidate[2] <= BREAK_X - 2.0
    else:
        # The documented Pi projection begins at x=281.2.  Keep 0.4 mm of
        # body margin to it, but use the otherwise wasted 1.8 mm strip that
        # the earlier conservative x=279 cutoff excluded.
        inside = candidate[0] >= BREAK_X + 2.0 and candidate[2] <= 280.8
    if not inside:
        return False
    # Deliberate passive-free routing lanes: one on each side of the fold and
    # a clock/data cross through the codec bank.  The 1.5 mm clear lanes are wide enough
    # for several 0.16 mm traces at the board rules, and a 0.25 mm body guard
    # prevents the packer from pinching them without throwing away a whole
    # additional component row.
    routing_corridors = (
        (176.25, 108.0, 177.75, 157.0),
        (192.25, 108.0, 193.75, 157.0),
        (217.75, 117.0, 219.25, 156.0),
        # BCLK/LRCK/serial-data trunk: between codec rows, then through the
        # clear slot between EEPROM and footswitch header toward the Pi.
        (198.0, 132.75, 278.50, 134.25),
        # MCLK/clock branch beside codec 2/4 joins oscillator and both rows to
        # the horizontal trunk without entering analog input fanout.
        (241.50, 112.0, 243.00, 157.0),
    )
    return not any(candidate[0] < x1 + 0.25 and candidate[2] + 0.25 > x0
                   and candidate[1] < y1 + 0.25 and candidate[3] + 0.25 > y0
                   for x0, y0, x1, y1 in routing_corridors)


def hard_fixed(path, fp):
    ref = fp.GetReference()
    return (path in edge_poses or path in critical_ic_poses
            or path in critical_chain_poses or path in {
        "J_PI", "J_AFE_LINK_AFE", "J_AFE_LINK_MAIN",
        "H1.MH", "H2.MH", "H3.MH", "H4.MH", "H_STACK_MAIN.MH",
        "H_STACK_MAIN_2.MH", "H_AFE_FAR_1.MH", "H_AFE_FAR_2.MH",
        "H_MAIN_FAR_1.MH", "H_MAIN_FAR_2.MH",
    } or ((ref.startswith("J") and not ref.startswith("JP"))
          or ref.startswith(("H", "X", "Y"))))


# Seed every noise-critical passive beside the IC pin or functional block it
# serves before the geometric packer runs.  This prevents the one-sided merge
# from scattering feedback, input-filter, decoupling, and clock parts merely
# because their original front/back courtyards collide.
broad_nets = {
    "GND", "PI_5V", "PI_5V_FUSED", "PI_3V3", "CODEC_3V3_A",
    "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3", "AFE_9V",
    "AFE_9V_RAW", "AFE_9V_FUSED", "VREF", "PIP_3V3", "BCLK",
    "LRCK", "LRCK_U6", "I2C_ROOT_SCL", "I2C_ROOT_SDA",
}
special_hosts = {
    "AFE_C5_U1_BYP.C": "AFE_U1_TL074.TL074HIDR",
    "AFE_C6_U2_BYP.C": "AFE_U2_TL074.TL074HIDR",
    "AFE_C7_U3_BYP.C": "AFE_U3_MONO_SUM",
    "AFE_C_PIP_LDO_BYPASS.C": "AFE_U_PIP_LDO",
    "AFE_C_PIP_LDO_IN.C": "AFE_U_PIP_LDO",
    "AFE_C_PIP_LDO_OUT.C": "AFE_U_PIP_LDO",
    "R_MCLK1.R": "Y1_MCLK.7N12288G33YC",
    "R_MCLK2.R": "Y1_MCLK.7N12288G33YC",
    "R_MCLK3.R": "Y1_MCLK.7N12288G33YC",
    "R_MCLK4.R": "Y1_MCLK.7N12288G33YC",
    "C_OSC_BYP.C": "Y1_MCLK.7N12288G33YC",
    "R_BCLK_SRC.R": "CODEC1.U_CODEC1.ES8388",
    "R_LRCK_SRC.R": "CODEC1.U_CODEC1.ES8388",
    "R_LRCK_U6_JUMPER.R": "CODEC2.U_CODEC2.ES8388",
    "R_ADC0.R": "CODEC1.U_CODEC1.ES8388",
    "R_ADC1.R": "CODEC2.U_CODEC2.ES8388",
    "R_ADC2.R": "CODEC3.U_CODEC3.ES8388",
    "R_ADC3.R": "CODEC4.U_CODEC4.ES8388",
    "R_DAC0.R": "J_PI",
    "C_MUX_HF.C": "U_I2C_MUX.TCA9548APWR",
    "R_MUX_RESET.R": "U_I2C_MUX.TCA9548APWR",
    "C_LDO_IN_BULK.C": "U_ANALOG_LDO.LP5907MFX-3_3_NOPB",
    "C_LDO_IN_HF.C": "U_ANALOG_LDO.LP5907MFX-3_3_NOPB",
    "C_LDO_OUT_BULK.C": "U_ANALOG_LDO.LP5907MFX-3_3_NOPB",
    "C_LDO_OUT_HF.C": "U_ANALOG_LDO.LP5907MFX-3_3_NOPB",
    "C_HP_L": "CODEC1.U_CODEC1.ES8388",
    "C_HP_R": "CODEC1.U_CODEC1.ES8388",
    "C_LINE_L": "CODEC1.U_CODEC1.ES8388",
    "C_LINE_R": "CODEC1.U_CODEC1.ES8388",
    "R_HP_L.R": "J_HEADPHONES",
    "R_HP_L_DIS.R": "J_HEADPHONES",
    "R_HP_R.R": "J_HEADPHONES",
    "R_HP_R_DIS.R": "J_HEADPHONES",
    "R_LINE_L.R": "J_LINE_OUT",
    "R_LINE_L_DIS.R": "J_LINE_OUT",
    "R_LINE_R.R": "J_LINE_OUT",
    "R_LINE_R_DIS.R": "J_LINE_OUT",
    "FB_HEADPHONE.FB": "CODEC1.U_CODEC1.ES8388",
    "AFE_R_MIC1_PIP.R": "AFE_J_MIC1_SOCKET",
    "AFE_R_MIC2_PIP.R": "AFE_J_MIC2_SOCKET",
    "AFE_R_MONO_ISO.R": "AFE_U3_MONO_SUM",
    "AFE_C_MONO_OUT": "AFE_U3_MONO_SUM",
    "AFE_R_MONO_DISCHARGE.R": "AFE_J_MONO_OUT",
    "D_ALT_ESD_1": "J_ALT_LINE",
    "D_ALT_ESD_2": "J_ALT_LINE",
    "AFE_D_ALT_ESD_MIC": "AFE_J_MIC1_SOCKET",
}
for index, codec in (
        (3, "CODEC2.U_CODEC2.ES8388"),
        (4, "CODEC2.U_CODEC2.ES8388"),
        (5, "CODEC3.U_CODEC3.ES8388"),
        (6, "CODEC3.U_CODEC3.ES8388"),
        (7, "CODEC4.U_CODEC4.ES8388"),
        (8, "CODEC4.U_CODEC4.ES8388")):
    special_hosts[f"C_CODEC_LINE_OUT{index}.C"] = codec
    special_hosts[f"R_CODEC_LINE_OUT{index}_ISO.R"] = "J_CODEC_LINE_OUTS"
    special_hosts[f"R_CODEC_LINE_OUT{index}_DIS.R"] = "J_CODEC_LINE_OUTS"
for channel in range(1, 9):
    special_hosts[f"AFE_CH{channel}.D{channel}_ESD"] = "AFE_J_PICKUPS"
    amplifier = "AFE_U1_TL074.TL074HIDR" if channel <= 4 else "AFE_U2_TL074.TL074HIDR"
    special_hosts[f"AFE_CH{channel}.R{channel}_IN_PROTECT.R"] = amplifier
    special_hosts[f"AFE_CH{channel}.C{channel}_IN_AC.C"] = amplifier
    special_hosts[f"AFE_CH{channel}.R{channel}_BIAS.R"] = amplifier
    special_hosts[f"AFE_CH{channel}.R{channel}_FB.R"] = amplifier
for channel in range(1, 7):
    special_hosts[f"AFE_R_RJ45_CH{channel}_LINK.R"] = "AFE_J_RJ45_BREAKOUT"
prefix_hosts = {
    "CODEC1.": "CODEC1.U_CODEC1.ES8388",
    "CODEC2.": "CODEC2.U_CODEC2.ES8388",
    "CODEC3.": "CODEC3.U_CODEC3.ES8388",
    "CODEC4.": "CODEC4.U_CODEC4.ES8388",
}
host_footprints = {path: integrated[path] for path in critical_ic_poses}
host_footprints["J_PI"] = integrated["J_PI"]
host_footprints["J_HEADPHONES"] = integrated["J_HEADPHONES"]
host_footprints["J_LINE_OUT"] = integrated["J_LINE_OUT"]
host_footprints["AFE_J_PICKUPS"] = integrated["AFE_J_PICKUPS"]
host_footprints["AFE_J_RJ45_BREAKOUT"] = integrated["AFE_J_RJ45_BREAKOUT"]
host_footprints["AFE_J_MIC1_SOCKET"] = integrated["AFE_J_MIC1_SOCKET"]
host_footprints["AFE_J_MIC2_SOCKET"] = integrated["AFE_J_MIC2_SOCKET"]
host_footprints["AFE_J_MONO_OUT"] = integrated["AFE_J_MONO_OUT"]
host_footprints["J_ALT_LINE"] = integrated["J_ALT_LINE"]
host_footprints["J_CODEC_LINE_OUTS"] = integrated["J_CODEC_LINE_OUTS"]


def net_names(fp):
    return {pad.GetNetname() for pad in fp.Pads() if pad.GetNetname()}


def source_nearest_host(path):
    if path.startswith("AFE_"):
        source = afe_paths.get(path[4:])
        candidates = [item for item in critical_ic_poses if item.startswith("AFE_")]
        source_map = afe_paths
        source_key = lambda item: item[4:]
    else:
        source = hat_paths.get(path)
        candidates = [item for item in critical_ic_poses if not item.startswith("AFE_")]
        source_map = hat_paths
        source_key = lambda item: item
    if source is None:
        return None
    sx, sy, _ = source_pose(source)
    ranked = []
    for host in candidates:
        original = source_map.get(source_key(host))
        if original is None:
            continue
        hx, hy, _ = source_pose(original)
        ranked.append((math.hypot(sx - hx, sy - hy), host))
    return min(ranked)[1] if ranked else None


affinity = {}
affinity_strength = {}
for path, fp in integrated.items():
    if hard_fixed(path, fp):
        continue
    host = special_hosts.get(path)
    strength = 100 if host else 0
    if host is None:
        for prefix, candidate in prefix_hosts.items():
            if path.startswith(prefix):
                host = candidate
                strength = 50
                break
    fp_nets = net_names(fp)
    if host is None:
        scored = []
        for candidate, host_fp in host_footprints.items():
            if path.startswith("AFE_") != candidate.startswith("AFE_"):
                continue
            shared = fp_nets & net_names(host_fp)
            # Broad rails do not identify which IC a bypass capacitor serves;
            # source-layout proximity handles those parts instead.
            score = sum(12 for net in shared if net not in broad_nets)
            if score:
                scored.append((score, candidate))
        if scored:
            strength, host = max(scored)
    if host is None:
        host = source_nearest_host(path)
        strength = 1 if host else 0
    if host is None:
        continue
    affinity[path] = host
    affinity_strength[path] = strength
    host_fp = host_footprints[host]
    shared = fp_nets & net_names(host_fp)
    pin_positions = [pad.GetPosition() for pad in host_fp.Pads()
                     if pad.GetNetname() in shared and pad.GetNetname() not in broad_nets]
    if pin_positions:
        tx = sum(point.x for point in pin_positions) / len(pin_positions) / 1e6
        ty = sum(point.y for point in pin_positions) / len(pin_positions) / 1e6
    else:
        point = host_fp.GetPosition()
        tx, ty = point.x / 1e6, point.y / 1e6
    slot = zlib.crc32(path.encode("utf-8")) % 12
    angle = 2.0 * math.pi * slot / 12.0
    radius = 2.4 + 0.35 * ((zlib.crc32((path + ":r").encode("utf-8"))) % 5)
    point = fp.GetPosition()
    put(fp, tx + radius * math.cos(angle), ty + radius * math.sin(angle),
        fp.GetOrientationDegrees())


# Once all SMT is on one side, resolve former front/back overlaps on a 0.5 mm
# grid.  The normal gap is 0.8 mm and the break is held clear by 2 mm.
hard = [(path, fp, box(fp)) for path, fp in integrated.items()
        if hard_fixed(path, fp)]
collisions = []
for (pa, fa, ba), (pb, fb, bb) in combinations(hard, 2):
    if overlap(ba, bb):
        if {pa, pb} in ({"J_PI", "H1.MH"}, {"J_PI", "H2.MH"}):
            # The official Pi header/mounting pattern leaves 0.65 mm between
            # these mechanical courtyards.  Copper clearances remain legal.
            continue
        if {pa, pb} in (
                {"AFE_J_MIC1", "AFE_J_MIC2"},
                {"J_HEADPHONES_BREAKOUT", "J_LINE_OUT_BREAKOUT"}):
            # Separate three-way headers deliberately abut on standard
            # 2.54 mm pitch so they may be cut from one continuous strip.
            continue
        collisions.append(f"{pa} {ba} / {pb} {bb}")
if collisions:
    raise RuntimeError("hard footprint overlap: " + ", ".join(collisions[:20]))

occupied = [item[2] for item in hard]
movable = [(path, fp) for path, fp in integrated.items()
           if not hard_fixed(path, fp)]
def placement_priority(item):
    path, fp = item
    nets = net_names(fp)
    decoupler = "GND" in nets and bool(nets & broad_nets - {"GND"})
    critical_special = path in special_hosts
    noise_critical = any(token in path for token in (
        "_FB.", "_BIAS.", "_RF.", "_TWEAK.", "_HF.",
        "_BYPASS.", "_IN_AC.", "ADCVREF", "VMID", "VREF",
    ))
    if critical_special:
        priority = -1
    elif noise_critical:
        priority = 0
    elif decoupler:
        priority = 1
    else:
        priority = 2 if affinity_strength.get(path, 0) >= 12 else 3
    b = box(fp)
    area = (b[2] - b[0]) * (b[3] - b[1])
    return priority, -area, path


movable.sort(key=placement_priority)
moved = 0
for path, fp in movable:
    p = fp.GetPosition()
    ox, oy = p.x / 1e6, p.y / 1e6
    original_rotation = fp.GetOrientationDegrees()
    offsets = [(0.0, 0.0)]
    for ring in range(1, 81):
        step = 0.5
        for i in range(-ring, ring + 1):
            offsets.extend(((i * step, -ring * step),
                            (i * step, ring * step)))
        for i in range(-ring + 1, ring):
            offsets.extend(((-ring * step, i * step),
                            (ring * step, i * step)))
    found = None
    # Test points and fiducials are exposed copper only, with no fitted body or
    # assembly courtyard.  A 0.5 mm packing gap is therefore safe for them;
    # all fitted parts retain the specified 0.8 mm body/courtyard separation.
    required_gap = (0.5 if fp.GetReference().startswith(("TP", "FID"))
                    else 0.8)
    for dx, dy in offsets:
        for rotation in (original_rotation, original_rotation + 90.0):
            fp.SetPosition(mm(ox + dx, oy + dy))
            fp.SetOrientationDegrees(rotation % 360)
            candidate = box(fp)
            if in_region(candidate, path) and not any(
                    overlap(candidate, other, required_gap)
                    for other in occupied):
                found = (candidate, ox + dx, oy + dy, rotation % 360)
                break
        if found:
            break
    if found is None:
        raise RuntimeError(f"could not repack {path} with 0.8 mm gap")
    candidate, x, y, rotation = found
    fp.SetPosition(mm(x, y))
    fp.SetOrientationDegrees(rotation)
    occupied.append(candidate)
    moved += abs(x - ox) > 0.01 or abs(y - oy) > 0.01

missing = sorted(set(integrated) - placed)
if missing:
    raise RuntimeError("unplaced generated footprints: " + ", ".join(missing))

# No body, courtyard, or pad may protrude from the carrier outline.  This is
# deliberately stricter than copper-to-edge DRC and catches edge-interface
# anchor mistakes before routing.
outside = []
for path, fp in integrated.items():
    b = box(fp)
    if b[0] < X0 or b[2] > X1 or b[1] < Y0 or b[3] > Y1:
        outside.append(f"{path} {b}")
if outside:
    raise RuntimeError("footprint outside board: " + "; ".join(outside))

pi_overlap = (281.2, 80.0, X1, Y1)
intrusions = []
for path, fp in integrated.items():
    if path == "J_PI" or not fp.IsFlipped():
        continue
    b = box(fp)
    if b[0] < pi_overlap[2] and b[2] > pi_overlap[0] \
            and b[1] < pi_overlap[3] and b[3] > pi_overlap[1]:
        intrusions.append(path)
if intrusions:
    raise RuntimeError("B-side footprint inside Pi projection: " + ", ".join(intrusions))

# Every THT connector is manual-fit and omitted from JLC assembly data.
for fp in board.GetFootprints():
    attrs = fp.GetAttributes()
    if not (attrs & pcbnew.FP_SMD) and fp.GetReference().startswith(("J", "JP")):
        fp.SetAttributes(attrs | pcbnew.FP_DNP | pcbnew.FP_EXCLUDE_FROM_POS_FILES)


def add_line(a, b, layer=pcbnew.Edge_Cuts, width=0.10):
    item = pcbnew.PCB_SHAPE(board)
    item.SetShape(pcbnew.SHAPE_T_SEGMENT)
    item.SetStart(mm(*a))
    item.SetEnd(mm(*b))
    item.SetLayer(layer)
    item.SetWidth(pcbnew.FromMM(width))
    board.Add(item)


def add_rect(x0, y0, x1, y1, layer, width=0.15):
    add_line((x0, y0), (x1, y0), layer, width)
    add_line((x1, y0), (x1, y1), layer, width)
    add_line((x1, y1), (x0, y1), layer, width)
    add_line((x0, y1), (x0, y0), layer, width)


def add_text(value, x, y, size=0.8, rotation=0, layer=pcbnew.B_SilkS):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(value)
    item.SetPosition(mm(x, y))
    item.SetLayer(layer)
    item.SetMirrored(layer == pcbnew.B_SilkS)
    item.SetTextSize(mm(size, size))
    item.SetTextThickness(pcbnew.FromMM(max(0.15, size * 0.15)))
    item.SetTextAngleDegrees(rotation)
    board.Add(item)


# Outer 190 x 65 mm outline.  The AFE break is a perforated straight hinge
# line; electrical traces cross at the 1x20 pad centres and perforations sit
# halfway between them.
add_rect(X0, Y0, X1, Y1, pcbnew.Edge_Cuts, 0.10)


def add_mouse_bite(index, y):
    footprint = pcbnew.FOOTPRINT(board)
    footprint.SetReference(f"MB{index}")
    footprint.SetValue("0.6 mm MOUSE BITES")
    footprint.SetPosition(mm(BREAK_X, y))
    footprint.SetAttributes(
        pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM
        | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    footprint.Reference().SetVisible(False)
    footprint.Value().SetVisible(False)
    pad = pcbnew.PAD(footprint)
    pad.SetNumber("")
    pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(mm(0.6, 0.6))
    pad.SetDrillSize(mm(0.6, 0.6))
    pad.SetLayerSet(pad.UnplatedHoleMask())
    pad.SetPosition(mm(BREAK_X, y))
    footprint.Add(pad)
    board.Add(footprint)


perforations = (103.5, *(108.27 + 2.54 * index for index in range(19)), 159.0)
for index, y in enumerate(perforations, 1):
    add_mouse_bite(index, y)

# Twenty direct, sacrificial bridges run between matching 1x20 pads.  Layers
# alternate, leaving ten bridges per copper side and every drill between nets.
# Pin 20 carries the static GPIO4 power-enable control to the AFE; the other
# nine formerly unused positions remain ground returns.
bridge_nets = (
    "SIG_CH1", "GND", "SIG_CH2", "GND", "SIG_CH3", "GND",
    "SIG_CH4", "GND", "SIG_CH5", "GND", "SIG_CH6", "GND",
    "SIG_CH7", "ALT_CH7_MIC", "SIG_CH8", "ALT_CH8_MIC",
    "GND", "GND", "GND", "PI_GPIO4_AFE_POWER_ENABLE",
)
for index, net_name in enumerate(bridge_nets):
        y = 107.0 + index * 2.54
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(mm(181.0, y))
        track.SetEnd(mm(189.0, y))
        track.SetWidth(pcbnew.FromMM(0.16))
        track.SetLayer(pcbnew.B_Cu if index % 2 == 0 else pcbnew.F_Cu)
        track.SetNet(board.FindNet(net_name))
        board.Add(track)

# Mechanical documentation.  The Pi is rotated -90 degrees: only its narrow
# GPIO strip overlaps x=281.2..290; processor, cooler and connector bank are to
# the right.  RJ45 daughterboard rectangle preserves the 34.00 x 27.81 mm plan.
add_rect(281.2, 80.0, 337.2, 165.0, pcbnew.Dwgs_User, 0.25)
add_rect(288.0, 91.0, 330.5, 154.5, pcbnew.Dwgs_User, 0.20)
add_rect(100.0, 110.0, 134.0, 137.81, pcbnew.Cmts_User, 0.20)
add_rect(248.0, 137.19, 282.0, 165.0, pcbnew.Cmts_User, 0.20)
add_text("RASPBERRY PI 5 - 85 x 56 - EXTENDS RIGHT", 309.0, 83.0,
         0.8, 90, pcbnew.Dwgs_User)
add_text("ACTIVE COOLER - 63.5 x 42.5 x 13.7", 326.5, 122.0,
         0.7, 90, pcbnew.Dwgs_User)
add_text("PICKUP RJ45 BOARD 34.00 x 27.81", 117.0, 111.0,
         0.7, 0, pcbnew.Cmts_User)
add_text("FOOTSWITCH RJ45 BOARD - JACK AT BOTTOM", 265.0, 163.5,
         0.6, 0, pcbnew.Cmts_User)
add_text("CUT AFTER SNAP", 186.5, 132.5, 0.8, 90, pcbnew.F_SilkS)
add_text("DETACHABLE AFE 85 mm", 142.5, 163.0, 0.8, 0, pcbnew.Cmts_User)
add_text("R4 LONG SIDE 2L / 190 x 65", 267.0, 161.5, 0.8, 0,
         pcbnew.F_SilkS)

# Explicit functional labels for every connector; the generated reference
# alone is not enough when wiring a hand-assembled prototype.
# These explicit positions keep every label legible after hand assembly and
# away from THT solder-mask openings.  All labels are on the otherwise-clear
# component-free top surface; the assembled SMT side is the bottom.
j_labels = {
    "AFE_J_PICKUPS": ("PICKUPS 1-8", 107.0, 127.5, 90),
    "AFE_J_RJ45_BREAKOUT": ("PICKUP RJ45", 136.0, 116.0, 90),
    "AFE_J_CLEAN_OUT": ("CLEAN OUT 1-8", 120.0, 157.0, 0),
    "AFE_J_MIC1_SOCKET": ("MIC1", 144.0, 111.2, 0),
    "AFE_J_MIC2_SOCKET": ("MIC2", 160.0, 111.2, 0),
    "AFE_J_MIC1": ("MIC1 WIRE", 142.0, 124.1, 0),
    "AFE_J_MIC2": ("MIC2 WIRE", 157.0, 124.1, 0),
    "AFE_J_MONO_OUT": ("MONO OUT", 166.0, 155.5, 0),
    "AFE_J_PWR": ("9V IN", 144.0, 154.5, 0),
    "J_AFE_LINK_AFE": ("AFE FOLD", 177.4, 132.5, 90),
    "J_AFE_LINK_MAIN": ("MAIN FOLD", 192.6, 132.5, 90),
    "J_HEADPHONES": ("HEADPHONES", 210.0, 108.3, 0),
    "J_LINE_OUT": ("LINE OUT", 225.0, 108.3, 0),
    "J_HEADPHONES_BREAKOUT": ("HP WIRE", 207.0, 121.1, 0),
    "J_LINE_OUT_BREAKOUT": ("LINE WIRE", 223.0, 121.1, 0),
    "J_FOOTSWITCH_BREAKOUT": ("FOOTSW RJ45", 254.7, 137.5, 90),
    "J_CONTROLS": ("CONTROLS 1-16", 276.8, 108.0, 0),
    "J_ALT_LINE": ("ALT IN 1-6", 202.5, 156.0, 0),
    "J_CODEC_LINE_OUTS": ("LINE OUT 3-8", 220.0, 156.0, 0),
    "J_PI": ("RASPBERRY PI 5", 280.5, 132.5, 90),
}
for path, (label, x, y, rotation) in j_labels.items():
    fp = integrated[path]
    add_text(f"{fp.GetReference()} {label}", x, y, 0.8, rotation,
             pcbnew.F_SilkS)

title = board.GetTitleBlock()
title.SetTitle("Long side-mounted Raspberry Pi 5 eight-channel audio carrier")
title.SetRevision("R4-LONG-2L")
title.SetDate("2026-08-07")
title.SetCompany("Open hardware")
origin = mm(X0, Y0)
board.GetDesignSettings().SetAuxOrigin(origin)
board.GetDesignSettings().SetGridOrigin(origin)
board.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.20)
board.RemoveUnusedNets(None)
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(placed)} circuit footprints; moved {moved} passives")
