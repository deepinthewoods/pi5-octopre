#!/usr/bin/env python3
"""Snap the analog bridge via to the centre-line of its B.Cu source track."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
track = pcbnew.PCB_TRACK(board)
track.SetStart(pcbnew.VECTOR2I_MM(112.4000, 69.9000))
track.SetEnd(pcbnew.VECTOR2I_MM(112.4125, 69.9125))
track.SetLayer(pcbnew.B_Cu)
track.SetWidth(pcbnew.FromMM(0.12))
track.SetNet(board.FindNet("CODEC_3V3_A"))
board.Add(track)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Snapped CODEC_3V3_A bridge via to its B.Cu source track")
