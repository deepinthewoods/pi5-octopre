#!/usr/bin/env python3
"""Build a HAT candidate by replacing selected nets from a router session."""

from pathlib import Path
import argparse
import shutil
import subprocess

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"


parser = argparse.ArgumentParser()
parser.add_argument("session", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("nets", nargs="+")
args = parser.parse_args()

args.output.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(SOURCE, args.output)
board = pcbnew.LoadBoard(str(args.output))
targets = set(args.nets)
removed = 0
for item in list(board.GetTracks()):
    if item.GetNetname() in targets:
        board.Delete(item)
        removed += 1
pcbnew.SaveBoard(str(args.output), board)

subprocess.run(
    [
        "python3", str(ROOT / "tools" / "import_freerouting_session.py"),
        str(args.output), str(args.session), "--only", *args.nets,
    ],
    cwd=ROOT,
    check=True,
)
print(f"Removed {removed} old items and rebuilt {args.output} for {len(targets)} nets")
