#!/usr/bin/env python3
"""Add the net-assigned continuous In1 GND plane before DSN export."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
if any(z.GetZoneName() == "GND_PLANE_CONTINUOUS" for z in board.Zones()):
    print("Continuous In1 GND plane already present")
else:
    zone = pcbnew.ZONE(board)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((100.20, 44.20), (164.80, 44.20),
                 (164.80, 99.80), (100.20, 99.80)):
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    zone.SetNet(board.FindNet("GND"))
    zone.SetLayer(pcbnew.In1_Cu)
    zone.SetZoneName("GND_PLANE_CONTINUOUS")
    zone.SetLocalClearance(pcbnew.FromMM(0.20))
    zone.SetMinThickness(pcbnew.FromMM(0.20))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    board.Add(zone)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    print("Added net-assigned continuous In1 GND plane")
