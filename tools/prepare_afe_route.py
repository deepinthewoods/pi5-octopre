#!/usr/bin/env python3
"""Apply R2 AFE routing classes and export its Specctra DSN."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "AFE" / "layout" / "afe_unrouted.dsn"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def add_class(name, width, clearance=0.16, via=0.60, drill=0.30):
    netclass = pcbnew.NETCLASS(name)
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(width))
    netclass.SetViaDiameter(pcbnew.FromMM(via))
    netclass.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = netclass


add_class("Power", 0.45, via=0.70, drill=0.35)
add_class("Analog", 0.25)

settings = board.GetDesignSettings().m_NetSettings
for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name in {"GND", "AFE_9V", "VREF"}:
        settings.SetNetclassPatternAssignment(name, "Power")
    elif (name.startswith(("PICKUP_", "SIG_CH", "CH", "MONO_",
                           "U1_OUT", "U2_OUT"))
          or name.endswith(("_AC", "_PROTECTED", "_BUFFERED", "_COUPLED"))):
        settings.SetNetclassPatternAssignment(name, "Analog")

pcbnew.SaveBoard(str(BOARD_PATH), board)
if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export AFE DSN")

# R3 is an incremental revision of the already-verified R2 layout.  Protect
# retained copper so Freerouting completes only the connections opened by the
# new output circuitry instead of repeatedly ripping up the whole audio board.
dsn = DSN_PATH.read_text()
DSN_PATH.write_text(dsn.replace("(type route)", "(type protect)"))

print(f"Exported {DSN_PATH.relative_to(ROOT)} with protected R2 copper and Power/Analog rules")
