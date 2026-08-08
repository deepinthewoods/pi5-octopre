#!/usr/bin/env python3
"""Reconnect the relocated C30 to the retained codec-2 LIN1 filter trunk."""

from pathlib import Path
import argparse
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = (ROOT / "boards" / "HAT_4L" / "layout" /
                  "r5-fine-move-candidates" / "candidate-005.kicad_pcb")

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
args = parser.parse_args()
shutil.copy2(args.source, args.output)
board = pcbnew.LoadBoard(str(args.output))
net = board.FindNet("CODEC2.CODEC2_LIN1_FILTERED")
points = ((128.225, 68.000), (128.800, 68.575),
          (130.800, 68.575), (131.325, 69.100))
for first, second in zip(points, points[1:]):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(net)
    board.Add(track)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(args.output), board)
print(f"Reconnected relocated C30 in {args.output}")
