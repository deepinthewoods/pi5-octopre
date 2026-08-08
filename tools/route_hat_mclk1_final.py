#!/usr/bin/env python3
"""Route the final HAT MCLK1 span after opening its codec-side corridor."""

from pathlib import Path
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-rin2-inner-candidate.kicad_pcb"
OUTPUT = LAYOUT / "mclk-final-candidate.kicad_pcb"
NET = "MCLK_CODEC1"


def millimetres(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

source_via = next(
    item for item in board.GetTracks()
    if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == NET
)
source = (*millimetres(source_via.GetPosition()), pcbnew.In2_Cu)
goal_pad = next(
    pad for pad in board.FindFootprintByReference("R60").Pads()
    if pad.GetNumber() == "2"
)
goal = (*millimetres(goal_pad.GetPosition()), pcbnew.F_Cu)

grid.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.17
grid.VIA_DIAMETER = 0.50
grid.VIA_DRILL = 0.30
grid.VIA_CLEARANCE_MARGIN = 0.36
grid.VIA_TRANSITION_COST = 25.0
grid.MAX_VISITED = 2_000_000
grid.route(board, NET, source, goal, pad=8.0, step=0.075)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Wrote {OUTPUT.relative_to(ROOT)}")
