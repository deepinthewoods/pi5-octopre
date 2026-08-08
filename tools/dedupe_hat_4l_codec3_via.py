#!/usr/bin/env python3
"""Remove a duplicate staged codec-3 output transition via."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
matches = [item for item in board.GetTracks()
           if isinstance(item, pcbnew.PCB_VIA)
           and item.GetNetname() == "CODEC3_ROUT2"
           and item.GetPosition() == pcbnew.VECTOR2I_MM(147.0, 92.0)]
if len(matches) != 2:
    raise RuntimeError(f"expected two staged vias, found {len(matches)}")
board.Delete(matches[-1])
pcbnew.SaveBoard(str(PATH), board)
print("Removed duplicate codec-3 staged via")
