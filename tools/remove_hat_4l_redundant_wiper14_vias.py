#!/usr/bin/env python3
"""Remove two wiper-14 vias made redundant by its continuous In2 route."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
sites = [pcbnew.VECTOR2I_MM(142.0, 87.93),
         pcbnew.VECTOR2I_MM(156.85, 87.18)]
removed = 0
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "CTRL_WIPER_14"
            and any(item.GetPosition() == site for site in sites)):
        board.Delete(item)
        removed += 1
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print(f"Removed {removed} redundant wiper-14 vias")
