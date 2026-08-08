#!/usr/bin/env python3
"""Apply R4 long-board net classes and export its two-layer Specctra DSN."""

from pathlib import Path
import re

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "long_2l_unrouted.dsn"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)
settings = board.GetDesignSettings().m_NetSettings
settings.GetDefaultNetclass().SetClearance(pcbnew.FromMM(0.10))
settings.GetDefaultNetclass().SetTrackWidth(pcbnew.FromMM(0.10))


def add_class(name, width, clearance=0.13, via=0.60, drill=0.30):
    item = pcbnew.NETCLASS(name)
    item.SetClearance(pcbnew.FromMM(clearance))
    item.SetTrackWidth(pcbnew.FromMM(width))
    item.SetViaDiameter(pcbnew.FromMM(via))
    item.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = item


add_class("Power", 0.25, 0.10, 0.60, 0.30)
add_class("Analog", 0.10, 0.10)
add_class("SensitiveAnalog", 0.10, 0.10)
add_class("DigitalClock", 0.10, 0.10)
add_class("Control", 0.10, 0.10)

power = {
    "GND", "PI_5V", "PI_5V_FUSED", "PI_3V3", "CODEC_3V3_A",
    "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3", "AFE_9V",
    "AFE_9V_RAW", "AFE_9V_FUSED", "VREF", "PIP_3V3",
}
clock = {
    "MCLK_12M288_RAW", "MCLK_CODEC1", "MCLK_CODEC2", "MCLK_CODEC3",
    "MCLK_CODEC4", "BCLK_CODEC1_SOURCE", "BCLK", "LRCK_CODEC1_SOURCE",
    "LRCK", "LRCK_U6", "ADC_SD0_CODEC", "ADC_SD1_CODEC", "ADC_SD2_CODEC",
    "ADC_SD3_CODEC", "ADC_SD0", "ADC_SD1", "ADC_SD2", "ADC_SD3",
    "DAC_SD_PI", "DAC_SD_CODEC1",
}
for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name in power:
        cls = "Power"
    elif name in clock:
        cls = "DigitalClock"
    elif name.startswith(("PICKUP_", "U1_IN", "U2_IN")) or name == "MONO_SUM_NODE":
        cls = "SensitiveAnalog"
    elif (name.startswith(("SIG_CH", "ALT_CH", "MIC", "CH", "MONO_",
                           "U1_OUT", "U2_OUT", "HEADPHONE_", "LINE_", "HP_",
                           "CODEC_LINE_OUT_"))
          or any(token in name for token in
                 ("LIN1", "RIN1", "LIN2", "RIN2", "LOUT", "ROUT"))
          or name.endswith(("_AC", "_PROTECTED", "_BUFFERED", "_COUPLED"))):
        cls = "Analog"
    elif (name.startswith(("CTRL_", "FOOTSW_", "PI_GPIO"))
          or "I2C" in name):
        cls = "Control"
    else:
        continue
    settings.SetNetclassPatternAssignment(name, cls)

pcbnew.SaveBoard(str(BOARD_PATH), board)
dsn_board = pcbnew.LoadBoard(str(BOARD_PATH))
for zone in list(dsn_board.Zones()):
    dsn_board.Delete(zone)
if not pcbnew.ExportSpecctraDSN(dsn_board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export long-board DSN")

# Ground is supplied by near-continuous pours.  Keep GND as a zero-pin network
# so Freerouting recognises the pre-routed dogbones/vias as fixed copper, but
# give it no GND terminals to connect.  Removing the entire network causes the
# router to discard those vias and route signals through their reserved space.
text = DSN_PATH.read_text(encoding="utf-8")
text, count = re.subn(
    r"\n    \(net GND\n      \(pins [^)]*\)\n    \)",
    "\n    (net GND\n      (pins)\n    )",
    text,
)
if count != 1:
    raise RuntimeError(f"expected one DSN GND net, found {count}")
# KiCad exports pre-routed copper as ordinary route items.  Protect the GND
# dogbones so Freerouting treats them strictly as obstacles and does not spend
# time normalising or optimising a zero-pin network.
text, protected = re.subn(
    r"\(net GND\)\(type route\)",
    "(net GND)(type fix)",
    text,
)
if protected < 200:
    raise RuntimeError(f"expected at least 200 protected GND items, found {protected}")
DSN_PATH.write_text(text, encoding="utf-8")
print(f"Exported {DSN_PATH.relative_to(ROOT)}; B.Cu is the primary signal side")
