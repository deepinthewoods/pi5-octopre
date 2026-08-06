#!/usr/bin/env python3
"""Remove HAT tracks that KiCad reports inside the Pi-header keepout."""

import json
from pathlib import Path
import subprocess
import tempfile

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"

with tempfile.NamedTemporaryFile(suffix=".json") as report:
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--format", "json",
         "--all-track-errors", "-o", report.name, str(PATH)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    data = json.load(report)

uuids = {
    item["uuid"]
    for violation in data["violations"]
    if (violation["type"] == "items_not_allowed"
        and "PI_HEADER_IN2_ESCAPE_KEEP_OUT" in violation["description"])
    for item in violation["items"]
    if item["description"].startswith(("Track ", "Via "))
}

board = pcbnew.LoadBoard(str(PATH))
removed = 0
for item in list(board.GetTracks()):
    if item.m_Uuid.AsString() in uuids:
        board.Remove(item)
        removed += 1
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"HAT: removed {removed} keepout-violating tracks/vias")
