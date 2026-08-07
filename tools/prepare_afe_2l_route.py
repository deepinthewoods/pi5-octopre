#!/usr/bin/env python3
"""Apply cost-reduced two-layer AFE rules and export its Specctra DSN."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "AFE_2L" / "layout" / "afe_2l_unrouted.dsn"
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)


def add_class(name, width, clearance=0.16, via=0.60, drill=0.30):
    netclass = pcbnew.NETCLASS(name)
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(width))
    netclass.SetViaDiameter(pcbnew.FromMM(via))
    netclass.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = netclass


add_class("Power", 0.50, via=0.70, drill=0.35)
add_class("Analog", 0.20)
add_class("SensitiveAnalog", 0.20, clearance=0.18)

settings = board.GetDesignSettings().m_NetSettings
for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name in {"GND", "AFE_9V", "AFE_9V_RAW", "AFE_9V_FUSED",
                "VREF", "PIP_3V3"}:
        settings.SetNetclassPatternAssignment(name, "Power")
    elif (name.startswith(("PICKUP_", "U1_IN", "U2_IN"))
          or name == "MONO_SUM_NODE"):
        settings.SetNetclassPatternAssignment(name, "SensitiveAnalog")
    elif (name.startswith(("PICKUP_", "SIG_CH", "ALT_CH", "MIC", "CH",
                           "MONO_", "U1_OUT", "U2_OUT"))
          or name.endswith(("_AC", "_PROTECTED", "_BUFFERED", "_COUPLED"))):
        settings.SetNetclassPatternAssignment(name, "Analog")

pcbnew.SaveBoard(str(BOARD_PATH), board)
pcbnew.SaveBoard(str(BOARD_PATH), board)
if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export AFE DSN")
print(f"Exported {DSN_PATH.relative_to(ROOT)} with two-layer cost routing rules")
