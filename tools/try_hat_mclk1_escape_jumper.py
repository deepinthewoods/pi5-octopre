#!/usr/bin/env python3
"""Generate codec-1 MCLK 0-ohm escape-jumper placement candidates."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
OUTPUT = Path("/tmp/hat-mclk1-jumper-candidates")
OUTPUT.mkdir(exist_ok=True)
LIBRARY = "/usr/share/kicad/footprints/Resistor_SMD.pretty"

positions = [
    (x, y, angle)
    for angle in (0.0, 90.0, 45.0, 135.0)
    for x in (117.8, 118.1, 118.4, 118.7)
    for y in (69.4, 69.7, 70.0, 70.3)
]

for index, (x, y, angle) in enumerate(positions, 1):
    target = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, target)
    board = pcbnew.LoadBoard(str(target))
    pin_net = pcbnew.NETINFO_ITEM(board, "MCLK_CODEC1_PIN")
    board.Add(pin_net)
    original_net = board.FindNet("MCLK_CODEC1")
    codec = board.FindFootprintByReference("U1")
    next(pad for pad in codec.Pads() if pad.GetNumber() == "1").SetNet(pin_net)
    jumper = pcbnew.FootprintLoad(LIBRARY, "R_0402_1005Metric")
    jumper.SetReference("R67")
    jumper.SetValue("0R MCLK1 ESCAPE")
    jumper.SetPosition(pcbnew.VECTOR2I_MM(x, y))
    jumper.SetOrientationDegrees(angle)
    jumper.SetLayer(pcbnew.F_Cu)
    for pad in jumper.Pads():
        pad.SetNet(pin_net if pad.GetNumber() == "1" else original_net)
    board.Add(jumper)
    pcbnew.SaveBoard(str(target), board)
print(f"Wrote {len(positions)} candidates to {OUTPUT}")
