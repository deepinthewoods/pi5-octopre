#!/usr/bin/env python3
"""Remove only HAT tracks identified by KiCad as too close to Edge.Cuts."""

import json
import subprocess
import tempfile
from pathlib import Path
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"
with tempfile.NamedTemporaryFile(suffix=".json") as report:
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json",
                    "--all-track-errors", "-o", report.name, str(PATH)],
                   check=True, stdout=subprocess.DEVNULL)
    data = json.load(report)

uuids = {
    item["uuid"]
    for violation in data["violations"]
    if violation["type"] == "copper_edge_clearance"
    for item in violation["items"]
    if item["description"].startswith(("Track ", "Via "))
}
board = pcbnew.LoadBoard(str(PATH))
removed = 0
for item in list(board.GetTracks()):
    if item.m_Uuid.AsString() in uuids:
        board.Remove(item)
        removed += 1
pcbnew.SaveBoard(str(PATH), board)
print(f"HAT: removed {removed} edge-clearance tracks")
