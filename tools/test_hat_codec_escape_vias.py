#!/usr/bin/env python3
"""Trial compact pad-centre transitions for the last codec escapes."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))

for net, pad_position, position in (
    ("CODEC1_I2C_SDA", (118.57, 68.40), (118.15, 68.40)),
    ("MCLK_CODEC1", (119.15, 69.43), (119.15, 69.85)),
    ("CODEC3_I2C_SDA", (120.77, 83.40), (120.35, 83.40)),
    ("BCLK", (137.45, 84.43), (137.45, 84.90)),
    ("LRCK", (138.35, 84.43), (138.35, 84.90)),
    ("ADC_SD3_CODEC", (138.93, 83.85), (139.35, 83.85)),
):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net))
    board.Add(via)
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*pad_position))
    track.SetEnd(pcbnew.VECTOR2I_MM(*position))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(board.FindNet(net))
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added trial final codec escape vias")
