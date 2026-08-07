#!/usr/bin/env python3
"""Remove only inherited R2 track/via items that collide with R3 parts."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
COPPER_CONFLICTS = {
    "clearance", "shorting_items", "hole_clearance", "solder_mask_bridge",
    "tracks_crossing", "hole_to_hole", "holes_co_located",
    "copper_edge_clearance",
}


def uuid_string(item):
    return str(item.m_Uuid.AsString())


def prune(board_name):
    board_path = ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb"
    total = 0
    for pass_number in range(1, 6):
        with tempfile.NamedTemporaryFile(suffix=".json") as report:
            subprocess.run(
                ["kicad-cli", "pcb", "drc", "--format", "json",
                 "--all-track-errors", "-o", report.name, str(board_path)],
                check=True, stdout=subprocess.DEVNULL,
            )
            data = json.load(report)
        conflict_uuids = {
            item["uuid"]
            for violation in data["violations"]
            if violation["type"] in COPPER_CONFLICTS
            for item in violation["items"]
            if item["description"].startswith(("Track ", "Via "))
        }
        if not conflict_uuids:
            break
        board = pcbnew.LoadBoard(str(board_path))
        remove = [item for item in board.GetTracks()
                  if uuid_string(item) in conflict_uuids]
        for item in remove:
            board.Remove(item)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(board_path), board)
        total += len(remove)
        print(f"{board_name}: conflict pass {pass_number} removed {len(remove)} items")
        if not remove:
            break
    print(f"{board_name}: removed {total} inherited collision items total")


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: prune_r3_conflicts.py HAT|AFE")
prune(sys.argv[1])
