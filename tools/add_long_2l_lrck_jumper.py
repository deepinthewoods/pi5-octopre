#!/usr/bin/env python3
"""Add the bottom-side 0603 LRCK crossover required by the two-layer route."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
LIBRARY = "/usr/share/kicad/footprints/Resistor_SMD.pretty"

board = pcbnew.LoadBoard(str(BOARD_PATH))
if board.FindFootprintByReference("R127") is not None:
    raise SystemExit("R127 already exists")

local_net = pcbnew.NETINFO_ITEM(board, "LRCK_U6")
board.Add(local_net)
lrck = board.FindNet("LRCK")
u6 = board.FindFootprintByReference("U6")
u6_pad = next(pad for pad in u6.Pads() if pad.GetNumber() == "7")
u6_pad.SetNet(local_net)

jumper = pcbnew.FootprintLoad(LIBRARY, "R_0603_1608Metric")
jumper.SetReference("R127")
jumper.SetValue("0R LRCK JUMPER")
board.Add(jumper)
jumper.SetPosition(pcbnew.VECTOR2I_MM(233.0, 123.35))
jumper.Flip(jumper.GetPosition(), False)
jumper.SetOrientationDegrees(90.0)
jumper.SetAttributes(pcbnew.FP_SMD)
jumper.Reference().SetVisible(False)

pads = list(jumper.Pads())
lower = max(pads, key=lambda pad: pad.GetPosition().y)
upper = min(pads, key=lambda pad: pad.GetPosition().y)
lower.SetNet(local_net)
upper.SetNet(lrck)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added R127 LRCK jumper on B.Cu")
