#!/usr/bin/env python3
"""Remove autorouter copper that KiCad identifies as unsafe.

Freerouting is used only to draft the dense two-layer signal geometry.  KiCad
is the manufacturing-rule authority.  Given a JSON DRC report, this script
deletes every imported track or via named in a copper-related violation while
preserving the twenty deliberate break bridges from the placement checkpoint.
The resulting gaps are subsequently repaired under KiCad's rules.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
arguments = [value for value in sys.argv[1:] if value != "--dangling"]
preferred_nets = {
    value.split("=", 1)[1]
    for value in arguments
    if value.startswith("--prefer-net=")
}
arguments = [value for value in arguments
             if not value.startswith("--prefer-net=")]
REPORT_PATH = (Path(arguments[0]) if arguments else
               ROOT / "boards" / "LONG_2L" / "layout" /
               "drc_routed_draft.json")

COPPER_FAULTS = {
    "clearance",
    "copper_edge_clearance",
    "hole_clearance",
    "hole_to_hole",
    "shorting_items",
    "solder_mask_bridge",
}
if "--dangling" in sys.argv:
    COPPER_FAULTS.update({"track_dangling", "via_dangling"})


board = pcbnew.LoadBoard(str(BOARD_PATH))
report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
by_uuid = {item.m_Uuid.AsString(): item for item in board.GetTracks()}

protected = set()
for item in board.GetTracks():
    if not isinstance(item, pcbnew.PCB_TRACK) or isinstance(item, pcbnew.PCB_VIA):
        continue
    sx = pcbnew.ToMM(item.GetStart().x)
    ex = pcbnew.ToMM(item.GetEnd().x)
    if abs(sx - 181.0) < 0.01 and abs(ex - 189.0) < 0.01:
        protected.add(item.m_Uuid.AsString())

bad = set()
for violation in report.get("violations", []):
    if violation.get("type") not in COPPER_FAULTS:
        continue
    for entry in violation.get("items", []):
        if preferred_nets:
            match = re.search(r"\[([^]]+)\]", entry.get("description", ""))
            if not match or match.group(1) not in preferred_nets:
                continue
        uuid = entry.get("uuid", "")
        if uuid in by_uuid and uuid not in protected:
            bad.add(uuid)

for uuid in bad:
    board.Delete(by_uuid[uuid])

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Removed {len(bad)} unsafe autorouter track/via items; "
      f"preserved {len(protected)} break bridges")
