#!/usr/bin/env python3
"""Recover the CODEC1 SDA route and move its one tight corner off C6."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "gap_close_rejected.kicad_pcb"
OUTPUT = LAYOUT / "layout.kicad_pcb"
BACKUP = LAYOUT / "layout_before_codec1.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

# The candidate clears C6 by 99.2 um.  Raise the two closest vertices 15 um;
# the adjoining segments follow them and connectivity is retained.
NUDGES = {
    (117.644399, 72.519400): (117.644399, 72.534400),
    (117.694400, 72.519400): (117.694400, 72.534400),
}


def mm(point):
    return (round(pcbnew.ToMM(point.x), 6), round(pcbnew.ToMM(point.y), 6))


board = pcbnew.LoadBoard(str(SOURCE))
net = board.FindNet("CODEC1_I2C_SDA")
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

if changed != 4:
    raise RuntimeError(f"expected four endpoint edits, made {changed}")

shutil.copy2(OUTPUT, BACKUP)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT)
print(f"Installed CODEC1 SDA candidate with {changed} endpoint edits")
