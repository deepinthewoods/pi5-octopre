#!/usr/bin/env python3
"""Apply the standard low-cost HAT drill rules and normalize GND stitches."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
settings = board.GetDesignSettings()
settings.m_MinThroughDrill = pcbnew.FromMM(0.30)
settings.m_ViasMinSize = pcbnew.FromMM(0.50)
settings.m_HoleClearance = pcbnew.FromMM(0.20)
settings.m_HoleToHoleMin = pcbnew.FromMM(0.25)
updated = 0
for item in board.GetTracks():
    if (isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "GND"
            and pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) < 0.50):
        item.SetWidth(pcbnew.FromMM(0.50))
        item.SetDrill(pcbnew.FromMM(0.30))
        updated += 1
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"Applied 0.50/0.30 mm via rules; normalized {updated} GND vias")
