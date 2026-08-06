#!/usr/bin/env python3
"""Add filled/capped 0.15 mm via-in-pad escapes to crowded R3 ADC pins."""

from pathlib import Path
import math
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
existing = [item for item in board.GetTracks() if isinstance(item, pcbnew.PCB_VIA)]

for ref, numbers in (
    ("U6", {"1", "2", "3", "4", "5", "11", "15", "16"}),
    ("U7", {"1", "2", "3", "4", "11", "12", "15", "16"}),
):
    footprint = board.FindFootprintByReference(ref)
    for pad in footprint.Pads():
        if pad.GetNumber() not in numbers:
            continue
        position = pad.GetPosition()
        at = (pcbnew.ToMM(position.x), pcbnew.ToMM(position.y))
        if any(math.dist(at, (pcbnew.ToMM(via.GetPosition().x),
                              pcbnew.ToMM(via.GetPosition().y))) < 0.01
               for via in existing):
            continue
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(position)
        via.SetWidth(pcbnew.FromMM(0.35))
        via.SetDrill(pcbnew.FromMM(0.15))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(pad.GetNet())
        board.Add(via)
        existing.append(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("HAT: added R3 ADC via-in-pad escapes")
