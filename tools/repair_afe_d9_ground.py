#!/usr/bin/env python3
"""Tie the microphone ESD ground pad into the front-side AFE ground plane."""

import argparse
from pathlib import Path

import pcbnew


parser = argparse.ArgumentParser()
parser.add_argument("--board", type=Path, required=True)
args = parser.parse_args()

board = pcbnew.LoadBoard(str(args.board.resolve()))
gnd = board.FindNet("GND")
pad = next(
    pad
    for pad in board.FindFootprintByReference("D9").Pads()
    if pad.GetNetname() == "GND"
)
start = pad.GetPosition()
old_end = pcbnew.VECTOR2I_MM(176.0, 61.95)
for item in list(board.GetTracks()):
    if item.GetNetname() != "GND":
        continue
    if isinstance(item, pcbnew.PCB_VIA) and item.GetPosition() == old_end:
        board.Delete(item)
    elif ((item.GetStart() == start and item.GetEnd() == old_end)
          or (item.GetStart() == old_end and item.GetEnd() == start)):
        board.Delete(item)

end = pcbnew.VECTOR2I_MM(171.0, 61.95)

track = pcbnew.PCB_TRACK(board)
track.SetStart(start)
track.SetEnd(end)
track.SetLayer(pcbnew.B_Cu)
track.SetWidth(pcbnew.FromMM(0.30))
track.SetNet(gnd)
board.Add(track)

via = pcbnew.PCB_VIA(board)
via.SetPosition(end)
via.SetWidth(pcbnew.FromMM(0.60))
via.SetDrill(pcbnew.FromMM(0.30))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(gnd)
board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(args.board.resolve()), board)
print("Connected D9 GND to the F.Cu plane at (171.0, 61.95)")
