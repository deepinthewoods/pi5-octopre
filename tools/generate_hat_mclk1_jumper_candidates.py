#!/usr/bin/env python3
"""Generate R0603 MCLK1 escape-jumper candidates for batch DRC."""

from pathlib import Path
import math
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
PROJECT = SOURCE.with_suffix(".kicad_pro")
OUTPUT = ROOT / "boards" / "HAT_4L" / "layout" / "mclk-jumper-candidates"
LIBRARY = "/usr/share/kicad/footprints/Resistor_SMD.pretty"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, net, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(net)
    board.Add(track)


pad1_points = [
    (119.15, 69.43), (118.95, 69.63), (118.75, 69.83),
    (118.55, 70.03), (119.15, 69.65), (118.90, 69.70),
]
angles = (75, 90, 105, 120, 135, 150, 165)
index = 0
for pad1 in pad1_points:
    for angle in angles:
        # KiCad's pad 1 is at local x=-0.825 and pad 2 at +0.825.
        direction = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
        pad2 = (pad1[0] + 1.65 * direction[0],
                pad1[1] + 1.65 * direction[1])
        centre = ((pad1[0] + pad2[0]) / 2, (pad1[1] + pad2[1]) / 2)
        index += 1
        board_path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
        project_path = board_path.with_suffix(".kicad_pro")
        shutil.copy2(SOURCE, board_path)
        shutil.copy2(PROJECT, project_path)
        board = pcbnew.LoadBoard(str(board_path))
        pin_net = pcbnew.NETINFO_ITEM(board, f"MCLK_CODEC1_PIN_{index:03d}")
        board.Add(pin_net)
        original = board.FindNet("MCLK_CODEC1")
        codec = board.FindFootprintByReference("U1")
        codec_pad = next(pad for pad in codec.Pads() if pad.GetNumber() == "1")
        codec_pad.SetNet(pin_net)
        jumper = pcbnew.FootprintLoad(LIBRARY, "R_0603_1608Metric")
        jumper.SetReference("R67")
        jumper.SetValue("0R MCLK1 ESCAPE")
        jumper.SetPosition(pcbnew.VECTOR2I_MM(*centre))
        jumper.SetOrientationDegrees(angle)
        jumper.SetLayer(pcbnew.F_Cu)
        for pad in jumper.Pads():
            pad.SetNet(pin_net if pad.GetNumber() == "1" else original)
        board.Add(jumper)
        add_track(board, pin_net, (119.15, 69.43), pad1)
        pcbnew.SaveBoard(str(board_path), board)
        (OUTPUT / f"candidate-{index:03d}.txt").write_text(
            f"pad1={pad1} pad2={pad2} centre={centre} angle={angle}\n"
        )
print(f"Wrote {index} R0603 candidates to {OUTPUT}")
