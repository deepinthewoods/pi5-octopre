#!/usr/bin/env python3
"""Recover the clean CODEC3 SDA route and nudge its sole tight corner."""

import shutil
import sys
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "gap_close_rejected.kicad_pcb"
OUTPUT = LAYOUT / "layout_codec3_candidate.kicad_pcb"
INSTALLED = LAYOUT / "layout.kicad_pcb"
BACKUP = LAYOUT / "layout_before_codec3.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

# The grid route missed C102 by 97.3 um against a 100 um rule.  Pulling the
# three corner vertices 20 um north preserves continuity and adds margin
# without approaching the parallel root-I2C corridor to the west.
NUDGES = {
    (123.400841, 93.080841): (123.400841, 93.100841),
    (123.450841, 93.130841): (123.450841, 93.150841),
    (123.450841, 93.230841): (123.450841, 93.250841),
}


def mm(point):
    return (round(pcbnew.ToMM(point.x), 6), round(pcbnew.ToMM(point.y), 6))


board = pcbnew.LoadBoard(str(SOURCE))
net = board.FindNet("CODEC3_I2C_SDA")
changed = 0
for track in board.GetTracks():
    if isinstance(track, pcbnew.PCB_VIA) or track.GetNetCode() != net.GetNetCode():
        continue
    start = mm(track.GetStart())
    end = mm(track.GetEnd())
    if start in NUDGES:
        track.SetStart(pcbnew.VECTOR2I_MM(*NUDGES[start]))
        changed += 1
    if end in NUDGES:
        track.SetEnd(pcbnew.VECTOR2I_MM(*NUDGES[end]))
        changed += 1

if changed != 6:
    raise RuntimeError(f"expected six endpoint edits, made {changed}")

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
destination = INSTALLED if "--install" in sys.argv else OUTPUT
if destination == INSTALLED:
    shutil.copy2(INSTALLED, BACKUP)
pcbnew.SaveBoard(str(destination), board)
if destination == INSTALLED:
    # pcbnew creates a default project beside a board saved under a new source
    # name. Restore the cost-board rules/netclasses before command-line DRC.
    shutil.copy2(PROJECT_TEMPLATE, PROJECT)
print(f"Wrote {destination.relative_to(ROOT)} with {changed} endpoint edits")
