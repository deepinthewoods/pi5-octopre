#!/usr/bin/env python3
"""Test the cleanup route with the HAT's ordinary 0.50/0.30 mm vias."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "all-ground-connected-candidate.kicad_pcb"
OUTPUT = LAYOUT / "all-ground-connected-standard-vias-candidate.kicad_pcb"

shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))
changed = 0
for item in board.GetTracks():
    if not isinstance(item, pcbnew.PCB_VIA):
        continue
    if (abs(pcbnew.ToMM(item.GetDrillValue()) - 0.20) < 0.01
            and abs(pcbnew.ToMM(item.GetWidth()) - 0.40) < 0.01):
        item.SetDrill(pcbnew.FromMM(0.30))
        item.SetWidth(pcbnew.FromMM(0.50))
        changed += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Promoted {changed} cleanup vias to 0.50/0.30 mm")
