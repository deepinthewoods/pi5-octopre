#!/usr/bin/env python3
"""Trial top-layer bridges between the two bottom-side control ICs."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))

net = "I2C_ROOT_SCL"
for position in ((131.975, 91.1375), (138.975, 91.1375)):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net))
    board.Add(via)

local_router.LAYERS = (pcbnew.In2_Cu,)
local_router.TRACK_WIDTH = 0.12
local_router.TRACK_CLEARANCE_MARGIN = 0.25
local_router.add_track(board, net, pcbnew.In2_Cu,
                       (131.975, 91.1375), (131.975, 90.35))
local_router.add_track(board, net, pcbnew.In2_Cu,
                       (138.975, 91.1375), (138.975, 90.35))
# Route between the two escaped endpoints after their local clearances have
# been validated.

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added trial controller I2C SCL bridge")
