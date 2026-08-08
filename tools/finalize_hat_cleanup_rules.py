#!/usr/bin/env python3
"""Install the completed HAT route and its declared high-density via rules."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "all-ground-connected-candidate.kicad_pcb"
OUTPUT = LAYOUT / "layout.kicad_pcb"
CHECKPOINT = LAYOUT / "routed_final_tht_2026-08-08.kicad_pcb"

shutil.copy2(SOURCE, OUTPUT)
board = pcbnew.LoadBoard(str(OUTPUT))
settings = board.GetDesignSettings()
settings.m_MinThroughDrill = pcbnew.FromMM(0.20)
settings.m_ViasMinSize = pcbnew.FromMM(0.40)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
shutil.copy2(OUTPUT, CHECKPOINT)
print("Installed final HAT route with 0.40/0.20 mm cleanup-via minimums")
