#!/usr/bin/env python3
"""Delete partial copper only on nets still reported electrically open."""

from __future__ import annotations

import json
import re
import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
parser = argparse.ArgumentParser()
parser.add_argument("report", type=Path)
parser.add_argument("--net", action="append", default=[],
                    help="also reset this named net (repeatable)")
parser.add_argument("--only-explicit", action="store_true",
                    help="reset only --net values, ignoring report open nets")
args = parser.parse_args()

report = json.loads(args.report.read_text(encoding="utf-8"))
open_nets = set(args.net)
if not args.only_explicit:
    for entry in report.get("unconnected_items", []):
        for item in entry.get("items", []):
            match = re.search(r"\[([^]]+)\]", item.get("description", ""))
            if match and match.group(1) != "GND":
                open_nets.add(match.group(1))

board = pcbnew.LoadBoard(str(BOARD_PATH))
deleted = 0
for item in list(board.GetTracks()):
    if item.GetNetname() not in open_nets:
        continue
    if isinstance(item, pcbnew.PCB_TRACK) and not isinstance(item, pcbnew.PCB_VIA):
        sx, ex = pcbnew.ToMM(item.GetStart().x), pcbnew.ToMM(item.GetEnd().x)
        if abs(sx - 181.0) < 0.01 and abs(ex - 189.0) < 0.01:
            continue
    board.Delete(item)
    deleted += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Reset {deleted} partial copper items on {len(open_nets)} open signal nets")
