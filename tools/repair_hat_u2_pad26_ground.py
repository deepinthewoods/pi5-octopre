#!/usr/bin/env python3
"""Open a short ground escape beside U2 pad 26 by jogging MCLK2."""

from pathlib import Path
import math
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "ground-pad-islands-final-candidate.kicad_pcb"
OUTPUT = LAYOUT / "u2-pad26-ground-candidate.kicad_pcb"
MCLK = "MCLK_CODEC2"


def xy(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


def add_track(board, net, first, second, layer=pcbnew.F_Cu):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(layer)
    item.SetNet(board.FindNet(net))
    board.Add(item)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA) or item.GetNetname() != MCLK
            or item.GetLayer() != pcbnew.F_Cu):
        continue
    endpoints = {tuple(round(value, 4) for value in xy(item.GetStart())),
                 tuple(round(value, 4) for value in xy(item.GetEnd()))}
    if endpoints == {(133.7287, 67.1620), (133.7287, 69.2203)}:
        board.Delete(item)
        break
else:
    raise RuntimeError("MCLK2 surface barrier not found")

pad = next(
    item for item in board.FindFootprintByReference("U2").Pads()
    if item.GetNumber() == "26"
)
start = xy(pad.GetPosition())
goals = sorted(
    (math.dist(start, xy(item.GetPosition())), xy(item.GetPosition()))
    for item in board.GetTracks()
    if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == "GND"
)

grid.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.20
grid.VIA_DIAMETER = 0.40
grid.VIA_DRILL = 0.20
grid.VIA_CLEARANCE_MARGIN = 0.30
grid.MAX_VISITED = 1_200_000
for _, goal in goals[:16]:
    try:
        grid.route(
            board, "GND",
            (*start, pcbnew.F_Cu), (*goal, pcbnew.F_Cu),
            pad=6.0, step=0.05,
        )
        print(f"Connected U2.26 to GND via at {goal}")
        break
    except RuntimeError:
        pass
else:
    raise RuntimeError("No U2.26 ground route after MCLK2 jog")

grid.LAYERS = (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu, pcbnew.F_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.20
grid.VIA_DIAMETER = 0.40
grid.VIA_DRILL = 0.20
grid.VIA_CLEARANCE_MARGIN = 0.30
grid.route(
    board, MCLK,
    (133.7287, 67.1620, pcbnew.In1_Cu),
    (133.7287, 69.2203, pcbnew.F_Cu),
    pad=7.0, step=0.05,
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Wrote {OUTPUT.relative_to(ROOT)}")
