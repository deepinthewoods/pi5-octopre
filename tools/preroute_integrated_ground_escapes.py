#!/usr/bin/env python3
"""Reserve ordinary through-via escapes for seven dense SMT GND pads."""

from pathlib import Path
import math
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


for reference, pad_number, direction in (
    ("U11", "11", (0.0, -1.0)),
    ("U7", "6", (0.0, 1.0)),
    ("U8", "18", (0.0, -1.0)),
    ("C74", "2", (1.0, 0.0)),
    # D4's geometric outward direction points at the adjacent channel clamp;
    # use the free west-side exit instead.
    ("D4", "2", (-1.0, 0.0)),
    ("C38", "2", (-1.0, 0.0)),
    ("U6", "4", (0.0, 1.0)),
):
    fp = board.FindFootprintByReference(reference)
    pad = next(p for p in fp.Pads() if p.GetNumber() == pad_number)
    anchor = pad.GetPosition()
    dx, dy = direction
    length = math.hypot(dx, dy)
    if length < 1e-6:
        raise RuntimeError(f"cannot infer outward direction for {reference}-{pad_number}")
    # Put the via beyond the package/pad edge, leaving a short solderable neck
    # rather than a via-in-pad opening.
    via_x = pcbnew.ToMM(anchor.x) + 0.75 * dx / length
    via_y = pcbnew.ToMM(anchor.y) + 0.75 * dy / length

    trace = pcbnew.PCB_TRACK(board)
    trace.SetStart(anchor)
    trace.SetEnd(mm(via_x, via_y))
    trace.SetWidth(pcbnew.FromMM(0.20))
    trace.SetLayer(pcbnew.F_Cu)
    trace.SetNet(gnd)
    trace.SetLocked(True)
    board.Add(trace)

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(mm(via_x, via_y))
    via.SetWidth(pcbnew.FromMM(0.55))
    via.SetDrill(pcbnew.FromMM(0.25))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    via.SetLocked(True)
    board.Add(via)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Reserved seven dense-pad GND escapes with standard through vias")
