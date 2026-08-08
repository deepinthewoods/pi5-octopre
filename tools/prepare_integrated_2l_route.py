#!/usr/bin/env python3
"""Apply integrated-board routing classes and export a two-layer DSN."""

from pathlib import Path
import math
import re
import sys
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "integrated_2l_unrouted.dsn"
INCLUDE_GROUND = "--include-ground" in sys.argv[1:]

board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)
settings = board.GetDesignSettings().m_NetSettings
settings.GetDefaultNetclass().SetClearance(pcbnew.FromMM(0.10))
settings.GetDefaultNetclass().SetTrackWidth(pcbnew.FromMM(0.12))


def add_class(name, width, clearance=0.10, via=0.55, drill=0.25):
    netclass = pcbnew.NETCLASS(name)
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(width))
    netclass.SetViaDiameter(pcbnew.FromMM(via))
    netclass.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = netclass


add_class("Power", 0.30, clearance=0.12, via=0.65, drill=0.30)
add_class("Analog", 0.15, clearance=0.12)
add_class("SensitiveAnalog", 0.16, clearance=0.15)
add_class("DigitalClock", 0.14, clearance=0.12)
add_class("Control", 0.12)

power_nets = {
    "GND", "PI_5V", "PI_5V_FUSED", "PI_3V3", "CODEC_3V3_A",
    "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3", "AFE_9V",
    "AFE_9V_RAW", "AFE_9V_FUSED", "VREF", "PIP_3V3",
}
clock_nets = {
    "MCLK_12M288_RAW", "MCLK_CODEC1", "MCLK_CODEC2", "MCLK_CODEC3",
    "MCLK_CODEC4", "BCLK_CODEC1_SOURCE", "BCLK", "LRCK_CODEC1_SOURCE",
    "LRCK", "ADC_SD0_CODEC", "ADC_SD1_CODEC", "ADC_SD2_CODEC",
    "ADC_SD3_CODEC", "ADC_SD0", "ADC_SD1", "ADC_SD2", "ADC_SD3",
    "DAC_SD_PI", "DAC_SD_CODEC1",
}

for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name in power_nets:
        settings.SetNetclassPatternAssignment(name, "Power")
    elif name in clock_nets:
        settings.SetNetclassPatternAssignment(name, "DigitalClock")
    elif (name.startswith(("PICKUP_", "U1_IN", "U2_IN"))
          or name == "MONO_SUM_NODE"):
        settings.SetNetclassPatternAssignment(name, "SensitiveAnalog")
    elif (name.startswith(("SIG_CH", "ALT_CH", "MIC", "CH", "MONO_",
                           "U1_OUT", "U2_OUT", "HEADPHONE_", "LINE_",
                           "HP_"))
          or any(token in name for token in (
              "LIN1", "RIN1", "LIN2", "RIN2", "LOUT", "ROUT",
          ))
          or name.endswith((
              "_AC", "_PROTECTED", "_BUFFERED", "_COUPLED",
          ))):
        settings.SetNetclassPatternAssignment(name, "Analog")
    elif (name.startswith(("CTRL_", "FOOTSW_", "PI_GPIO"))
          or "I2C" in name or name in {"SPI_SCLK", "SPI_MOSI", "SPI_MISO"}):
        settings.SetNetclassPatternAssignment(name, "Control")

pcbnew.SaveBoard(str(BOARD_PATH), board)

# Broad ground fills are added after routing.  The normal first pass removes
# GND so important audio paths run before the plane is poured.  A final
# co-optimised pass can retain GND when the completed signal route would
# otherwise fragment the two-layer fill into disconnected pockets.
dsn_board = pcbnew.LoadBoard(str(BOARD_PATH))
for zone in list(dsn_board.Zones()):
    dsn_board.Delete(zone)


def add_keepout(layer, points, name):
    zone = pcbnew.ZONE(dsn_board)
    zone.SetZoneName(name)
    zone.SetIsRuleArea(True)
    zone.SetLayer(layer)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    zone.SetDoNotAllowCopperPour(False)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in points:
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    dsn_board.Add(zone)


# Ground escapes reserved before bulk routing remain on the real board.  Turn
# their temporary DSN copies into small obstacles, then remove GND from the
# router's connection list as usual.
for index, item in enumerate(list(dsn_board.GetTracks()), 1):
    if item.GetNetname() != "GND":
        continue
    if isinstance(item, pcbnew.PCB_VIA):
        point = item.GetPosition()
        x, y = pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)
        radius = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2 + 0.14
        points = ((x - radius, y - radius), (x + radius, y - radius),
                  (x + radius, y + radius), (x - radius, y + radius))
        add_keepout(pcbnew.F_Cu, points, f"GND_ESCAPE_F_{index}")
        add_keepout(pcbnew.B_Cu, points, f"GND_ESCAPE_B_{index}")
    else:
        start, end = item.GetStart(), item.GetEnd()
        x0, y0 = pcbnew.ToMM(start.x), pcbnew.ToMM(start.y)
        x1, y1 = pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        radius = pcbnew.ToMM(item.GetWidth()) / 2 + 0.14
        ux, uy = dx / length, dy / length
        px, py = -uy * radius, ux * radius
        points = (
            (x0 - ux * radius + px, y0 - uy * radius + py),
            (x1 + ux * radius + px, y1 + uy * radius + py),
            (x1 + ux * radius - px, y1 + uy * radius - py),
            (x0 - ux * radius - px, y0 - uy * radius - py),
        )
        add_keepout(item.GetLayer(), points, f"GND_ESCAPE_TRACK_{index}")
    dsn_board.Delete(item)

if not pcbnew.ExportSpecctraDSN(dsn_board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export integrated-board DSN")

dsn_text = DSN_PATH.read_text()
if not INCLUDE_GROUND:
    pattern = r"\n    \(net GND\n      \(pins [^)]*\)\n    \)"
    dsn_text, count = re.subn(pattern, "", dsn_text)
    if count != 1:
        raise RuntimeError(f"expected one DSN GND network entry, found {count}")
    dsn_text = re.sub(r"(?<!\S)GND(?!\S)", "", dsn_text)
DSN_PATH.write_text(dsn_text)

print(
    f"Exported {DSN_PATH.relative_to(ROOT)} with two-layer "
    "Power/Analog/SensitiveAnalog/DigitalClock/Control rules "
    f"({'including' if INCLUDE_GROUND else 'excluding'} GND)"
)
