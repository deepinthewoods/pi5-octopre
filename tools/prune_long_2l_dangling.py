#!/usr/bin/env python3
"""Remove each reported dangling copper tail back to its first pad/junction."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
if len(sys.argv) != 2:
    raise SystemExit("usage: prune_long_2l_dangling.py DRC.json")

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
board = pcbnew.LoadBoard(str(BOARD_PATH))
conductors = list(board.GetTracks())
by_uuid = {item.m_Uuid.AsString(): item for item in conductors}


def pkey(point):
    return point.x, point.y


at = defaultdict(list)
for item in conductors:
    if isinstance(item, pcbnew.PCB_VIA):
        key = pkey(item.GetPosition())
        at[(key, pcbnew.F_Cu)].append(item)
        at[(key, pcbnew.B_Cu)].append(item)
    else:
        at[(pkey(item.GetStart()), item.GetLayer())].append(item)
        at[(pkey(item.GetEnd()), item.GetLayer())].append(item)

pads_at = defaultdict(list)
for fp in board.GetFootprints():
    for pad in fp.Pads():
        key = pkey(pad.GetPosition())
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if pad.GetLayerSet().Contains(layer):
                pads_at[(key, layer)].append(pad)

deleted = set()
for violation in report.get("violations", []):
    if violation.get("type") not in ("track_dangling", "via_dangling"):
        continue
    entry = violation.get("items", [{}])[0]
    current = by_uuid.get(entry.get("uuid", ""))
    if current is None or current.m_Uuid.AsString() in deleted:
        continue
    dangling = pcbnew.VECTOR2I_MM(float(entry["pos"]["x"]),
                                  float(entry["pos"]["y"]))
    while current is not None and current.m_Uuid.AsString() not in deleted:
        uuid = current.m_Uuid.AsString()
        netcode = current.GetNetCode()
        if isinstance(current, pcbnew.PCB_VIA):
            junction = current.GetPosition()
            layers = (pcbnew.F_Cu, pcbnew.B_Cu)
        else:
            start, end = current.GetStart(), current.GetEnd()
            ds = (start.x - dangling.x) ** 2 + (start.y - dangling.y) ** 2
            de = (end.x - dangling.x) ** 2 + (end.y - dangling.y) ** 2
            junction = end if ds <= de else start
            layers = (current.GetLayer(),)
        deleted.add(uuid)

        # Stop at a real net pad or at a branch.  Otherwise the sole remaining
        # conductor is the next segment in this dead tail.
        if any(pad.GetNetCode() == netcode
               for layer in layers
               for pad in pads_at.get((pkey(junction), layer), ())):
            break
        neighbors = {
            item.m_Uuid.AsString(): item
            for layer in layers
            for item in at.get((pkey(junction), layer), ())
            if item.m_Uuid.AsString() not in deleted
            and item.GetNetCode() == netcode
        }
        if len(neighbors) != 1:
            break
        current = next(iter(neighbors.values()))
        dangling = junction

for uuid in deleted:
    # Remove() detaches the exact BOARD_ITEM immediately.  Delete() is queued
    # by some pcbnew builds and left isolated one-grid stubs in the saved file.
    board.Remove(by_uuid[uuid])
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Pruned {len(deleted)} copper items from dangling tails")
