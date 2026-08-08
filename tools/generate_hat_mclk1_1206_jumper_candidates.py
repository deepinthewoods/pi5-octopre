#!/usr/bin/env python3
"""Generate long 1206 MCLK1 escape-jumper candidates for batch DRC."""

from pathlib import Path
import math
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "layout.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "mclk-1206-jumper-candidates"
LIBRARY = "/usr/share/kicad/footprints/Resistor_SMD.pretty"
OUTPUT.mkdir(exist_ok=True)

pad1_points = [
    (119.15, 69.55), (119.05, 69.65), (118.95, 69.75),
    (118.85, 69.85), (119.25, 69.65), (119.25, 69.80),
]
angles = tuple(range(80, 181, 5))
index = 0
for pad1 in pad1_points:
    for angle in angles:
        direction = (math.cos(math.radians(angle)),
                     math.sin(math.radians(angle)))
        pad2 = (pad1[0] + 2.925 * direction[0],
                pad1[1] + 2.925 * direction[1])
        centre = ((pad1[0] + pad2[0]) / 2,
                  (pad1[1] + pad2[1]) / 2)
        index += 1
        board_path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
        shutil.copy2(SOURCE, board_path)
        shutil.copy2(PROJECT, board_path.with_suffix(".kicad_pro"))
        board = pcbnew.LoadBoard(str(board_path))
        pin_net = pcbnew.NETINFO_ITEM(board, f"MCLK_CODEC1_PIN_{index:03d}")
        board.Add(pin_net)
        original = board.FindNet("MCLK_CODEC1")
        codec = board.FindFootprintByReference("U1")
        codec_pad = next(pad for pad in codec.Pads() if pad.GetNumber() == "1")
        codec_pad.SetNet(pin_net)
        jumper = pcbnew.FootprintLoad(LIBRARY, "R_1206_3216Metric")
        jumper.SetReference("R67")
        jumper.SetValue("0R MCLK1 ESCAPE")
        jumper.SetPosition(pcbnew.VECTOR2I_MM(*centre))
        jumper.SetOrientationDegrees(angle)
        jumper.SetLayer(pcbnew.F_Cu)
        for pad in jumper.Pads():
            pad.SetNet(pin_net if pad.GetNumber() == "1" else original)
        board.Add(jumper)
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pcbnew.VECTOR2I_MM(119.15, 69.43))
        track.SetEnd(pcbnew.VECTOR2I_MM(*pad1))
        track.SetWidth(pcbnew.FromMM(0.12))
        track.SetLayer(pcbnew.F_Cu)
        track.SetNet(pin_net)
        board.Add(track)
        pcbnew.SaveBoard(str(board_path), board)
        (OUTPUT / f"candidate-{index:03d}.txt").write_text(
            f"pad1={pad1} pad2={pad2} centre={centre} angle={angle}\n"
        )
print(f"Wrote {index} R1206 candidates to {OUTPUT}")
