#!/usr/bin/env python3
"""Apply cost-reduced two-layer AFE rules and export its Specctra DSN."""

import argparse
from pathlib import Path
import re
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument(
    "--board",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb",
)
parser.add_argument(
    "--dsn",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "afe_2l_unrouted.dsn",
)
args = parser.parse_args()
BOARD_PATH = args.board.resolve()
DSN_PATH = args.dsn.resolve()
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
add_class("GroundPlane", 0.50, via=0.70, drill=0.35)

settings = board.GetDesignSettings().m_NetSettings
for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name == "GND":
        settings.SetNetclassPatternAssignment(name, "GroundPlane")
    elif name in {"AFE_9V", "AFE_9V_RAW", "AFE_9V_FUSED",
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
if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export AFE DSN")

# Ground is completed by broad stitched pours after signal routing. Removing
# it from the temporary Specctra network avoids a dense web of unnecessary
# two-layer ground traces that would fragment those planes.
dsn_text = DSN_PATH.read_text()
dsn_text, count = re.subn(
    r"\n    \(net GND\n      \(pins [^)]*\)\n    \)", "", dsn_text
)
if count != 1:
    raise RuntimeError(f"expected one DSN GND network entry, found {count}")
dsn_text = re.sub(r"(?<!\S)GND(?!\S)", "", dsn_text)
DSN_PATH.write_text(dsn_text)
print(f"Exported {DSN_PATH.relative_to(ROOT)} with two-layer cost routing rules")
