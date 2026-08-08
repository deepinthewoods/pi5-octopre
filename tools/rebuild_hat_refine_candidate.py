#!/usr/bin/env python3
"""Rebuild a HAT candidate from a full Freerouting refinement session."""

import argparse
from pathlib import Path
import shutil
import subprocess

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
PRESERVED = {
    *(f"CTRL_WIPER_{index:02d}" for index in range(1, 17)),
    "LRCK_CODEC1_SOURCE",
    "CODEC1_ROUT2",
    "GND",
}

parser = argparse.ArgumentParser()
parser.add_argument("session", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()

args.output.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(SOURCE, args.output)
board = pcbnew.LoadBoard(str(args.output))
removed = 0
for item in list(board.GetTracks()):
    if item.GetNetname() not in PRESERVED:
        board.Delete(item)
        removed += 1
pcbnew.SaveBoard(str(args.output), board)
subprocess.run(
    [
        "python3", str(ROOT / "tools" / "import_freerouting_session.py"),
        str(args.output), str(args.session),
    ],
    cwd=ROOT,
    check=True,
)
print(f"Removed {removed} superseded items and rebuilt {args.output}")
