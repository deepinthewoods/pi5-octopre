#!/usr/bin/env python3
"""Extend U1 MCLK to a clear transition-via site left of C13."""

import shutil
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

board = pcbnew.LoadBoard(str(BOARD_PATH))
net = board.FindNet("MCLK_CODEC1")

track = pcbnew.PCB_TRACK(board)
track.SetStart(pcbnew.VECTOR2I_MM(119.0500, 70.7500))
track.SetEnd(pcbnew.VECTOR2I_MM(118.2500, 70.7500))
track.SetLayer(pcbnew.F_Cu)
track.SetWidth(pcbnew.FromMM(0.12))
track.SetNet(net)
board.Add(track)

via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(118.2500, 70.7500))
via.SetWidth(pcbnew.FromMM(0.35))
via.SetDrill(pcbnew.FromMM(0.15))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(net)
board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Extended MCLK_CODEC1 to a clear via at 118.25, 70.75 mm")
