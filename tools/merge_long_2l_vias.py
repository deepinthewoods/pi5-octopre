#!/usr/bin/env python3
"""Merge same-net vias reported as co-located or too close."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
if len(sys.argv) != 2:
    raise SystemExit("usage: merge_long_2l_vias.py DRC.json")

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
board = pcbnew.LoadBoard(str(BOARD_PATH))
vias = {item.m_Uuid.AsString(): item for item in board.GetTracks()
        if isinstance(item, pcbnew.PCB_VIA)}
graph = defaultdict(set)
for violation in report.get("violations", []):
    if violation.get("type") not in ("holes_co_located", "hole_to_hole"):
        continue
    uuids = [item.get("uuid", "") for item in violation.get("items", [])]
    if len(uuids) != 2 or uuids[0] not in vias or uuids[1] not in vias:
        continue
    if vias[uuids[0]].GetNetCode() != vias[uuids[1]].GetNetCode():
        continue
    graph[uuids[0]].add(uuids[1])
    graph[uuids[1]].add(uuids[0])

seen = set()
removed = 0
for start in list(graph):
    if start in seen:
        continue
    stack = [start]
    component = []
    while stack:
        uuid = stack.pop()
        if uuid in seen:
            continue
        seen.add(uuid)
        component.append(uuid)
        stack.extend(graph[uuid] - seen)
    keeper = vias[component[0]]
    net = keeper.GetNet()
    kp = keeper.GetPosition()
    width = 0.35 if keeper.GetNetname() in {
        "PI_5V", "PI_3V3", "CODEC_3V3_A", "CODEC_3V3_D",
    } else 0.15
    for uuid in component[1:]:
        via = vias[uuid]
        vp = via.GetPosition()
        if vp != kp:
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                track = pcbnew.PCB_TRACK(board)
                track.SetStart(vp)
                track.SetEnd(kp)
                track.SetLayer(layer)
                track.SetWidth(pcbnew.FromMM(width))
                track.SetNet(net)
                board.Add(track)
        board.Delete(via)
        removed += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Merged {removed} duplicate/near same-net vias")
