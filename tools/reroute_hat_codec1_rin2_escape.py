#!/usr/bin/env python3
"""Move CODEC1 RIN2 off B.Cu to clear the final MCLK1 escape corridor.

The source board already contains the legal MCLK1 source via and a local
CODEC_3V3_HP detour.  Only the bottom-layer part of the filtered RIN2 net is
replaced: its existing codec-side via is retained, the long run moves to In2,
and one ordinary 0.50/0.30 mm through-via returns beside C18/R4.
"""

from pathlib import Path
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-hp-full-detour-candidates" / "candidate-013.kicad_pcb"
OUTPUT = LAYOUT / "mclk-rin2-inner-candidate.kicad_pcb"
NET = "CODEC1.CODEC1_RIN2_FILTERED"


def millimetres(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

# Retain the F.Cu codec fan-out and its existing through-via.  The crossed
# B.Cu run, including the short C18/R4 branch, is rebuilt as one clean path.
removed = 0
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == NET
            and item.GetLayer() == pcbnew.B_Cu):
        board.Delete(item)
        removed += 1

source_via = next(
    item for item in board.GetTracks()
    if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == NET
)
source = (*millimetres(source_via.GetPosition()), pcbnew.In2_Cu)
goal_pad = next(
    pad for pad in board.FindFootprintByReference("C18").Pads()
    if pad.GetNumber() == "1"
)
pad_xy = millimetres(goal_pad.GetPosition())
# This landing is in the open channel immediately below C18/R4.  Keeping the
# A* search on In2 until this point prevents it from returning to crowded
# bottom copper early merely because that path is geometrically shorter.
landing = (126.80, 68.20)

grid.LAYERS = (pcbnew.In1_Cu, pcbnew.In2_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.17
grid.VIA_DIAMETER = 0.50
grid.VIA_DRILL = 0.30
grid.VIA_CLEARANCE_MARGIN = 0.36
grid.MAX_VISITED = 900_000
grid.route(board, NET, source, (*landing, pcbnew.In2_Cu), pad=5.0, step=0.05)
if not any(
    isinstance(item, pcbnew.PCB_VIA)
    and abs(millimetres(item.GetPosition())[0] - landing[0]) < 0.01
    and abs(millimetres(item.GetPosition())[1] - landing[1]) < 0.01
    for item in board.GetTracks()
):
    grid.add_via(board, NET, landing)
grid.add_track(board, NET, pcbnew.B_Cu, landing, pad_xy)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Removed {removed} B.Cu tracks and wrote {OUTPUT.relative_to(ROOT)}")
