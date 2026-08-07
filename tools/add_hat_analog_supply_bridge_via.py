#!/usr/bin/env python3
"""Expose the left CODEC_3V3_A group on In2 for a clean MCLK detour."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(112.4000, 69.9000))
via.SetWidth(pcbnew.FromMM(0.35))
via.SetDrill(pcbnew.FromMM(0.15))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(board.FindNet("CODEC_3V3_A"))
board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Added CODEC_3V3_A bridge via at 112.40, 69.90 mm")
