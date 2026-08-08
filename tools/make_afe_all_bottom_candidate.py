#!/usr/bin/env python3
"""Create an unrouted AFE placement candidate from the routed production PCB."""

import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument(
    "--source",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb",
)
parser.add_argument(
    "--output",
    type=Path,
    default=ROOT / "boards" / "AFE_2L" / "layout" / "afe_all_bottom_candidate.kicad_pcb",
)
args = parser.parse_args()

board = pcbnew.LoadBoard(str(args.source.resolve()))
if board is None:
    raise RuntimeError(f"failed to load {args.source}")

for item in list(board.GetTracks()):
    board.Delete(item)
for zone in list(board.Zones()):
    board.Delete(zone)

args.output.parent.mkdir(parents=True, exist_ok=True)
pcbnew.SaveBoard(str(args.output.resolve()), board)
print(f"Created unrouted candidate {args.output}")
