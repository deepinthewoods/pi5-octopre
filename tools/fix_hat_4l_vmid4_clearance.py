#!/usr/bin/env python3
"""Detour one codec-4 VMID segment around the adjacent input via."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
target = "98c5ebd3-7297-46d9-9f21-79ba4e10fd64"
old = next(item for item in board.GetTracks()
           if item.m_Uuid.AsString() == target)
board.Delete(old)
net = board.FindNet("CODEC4.CODEC4_VMID")
for start, end in (
    ((134.20, 80.45), (134.50, 79.60)),
    ((134.50, 79.60), (135.075, 79.60)),
):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.20))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(net)
    board.Add(track)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Detoured codec-4 VMID around the RIN2 via")
