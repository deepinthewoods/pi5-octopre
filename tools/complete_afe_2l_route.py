#!/usr/bin/env python3
"""Close the two local connections left by the two-layer AFE autoroute."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))

# Restrict the shared clearance-aware local router to the actual cost stack.
local_router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
local_router.TRACK_WIDTH = 0.20
# Grid segments can cut diagonally between sampled points. Use deliberately
# conservative margins so the finished 0.20 mm tracks still satisfy the
# board's 0.16 mm copper rule after geometric simplification.
local_router.TRACK_CLEARANCE_MARGIN = 0.40
local_router.VIA_CLEARANCE_MARGIN = 0.45

local_router.route(
    board, "PICKUP_2",
    (126.04, 47.40, pcbnew.B_Cu),
    (126.04, 54.85, pcbnew.B_Cu),
    pad=4.0, step=0.025,
)
local_router.route(
    board, "U1_OUT3",
    (127.23, 62.19, pcbnew.F_Cu),
    (133.175, 92.80, pcbnew.B_Cu),
    pad=5.0, step=0.025,
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Completed two-layer AFE local routes")
