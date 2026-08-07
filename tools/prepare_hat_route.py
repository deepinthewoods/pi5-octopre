#!/usr/bin/env python3
"""Apply HAT routing classes and export a Specctra DSN for Freerouting."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "HAT" / "layout" / "hat_unrouted.dsn"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(6)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
board.SetLayerType(pcbnew.In3_Cu, pcbnew.LT_SIGNAL)
board.SetLayerType(pcbnew.In4_Cu, pcbnew.LT_POWER)
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(
    pcbnew.FromMM(0.10)
)
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetTrackWidth(
    pcbnew.FromMM(0.12)
)


def add_class(name, width, clearance=0.10, via=0.6, drill=0.3):
    netclass = pcbnew.NETCLASS(name)
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(width))
    netclass.SetViaDiameter(pcbnew.FromMM(via))
    netclass.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = netclass


add_class("Power", 0.30, via=0.7, drill=0.35)
add_class("Analog", 0.20)
add_class("DigitalClock", 0.16)

settings = board.GetDesignSettings().m_NetSettings
power_nets = {
    "GND", "PI_5V", "PI_5V_FUSED", "PI_3V3",
    "CODEC_3V3_A", "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3",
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
    elif (name.startswith(("SIG_CH", "ALT_CH"))
          or "LIN1" in name or "RIN1" in name
          or "LIN2" in name or "RIN2" in name
          or "LOUT" in name or "ROUT" in name or name.startswith("HP_")
          or name.startswith("HEADPHONE_") or name.startswith("LINE_")):
        settings.SetNetclassPatternAssignment(name, "Analog")

pcbnew.SaveBoard(str(BOARD_PATH), board)
if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export HAT DSN")

print(f"Exported {DSN_PATH.relative_to(ROOT)} with six-layer Power/Analog/DigitalClock rules")
