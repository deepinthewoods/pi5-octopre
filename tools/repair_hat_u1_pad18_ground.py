#!/usr/bin/env python3
"""Open U1 pad 18's ground escape and jog the adjacent ADCVREF fan-out."""

from pathlib import Path
import math
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "ground-pad-islands-final2-candidate.kicad_pcb"
OUTPUT = LAYOUT / "u1-pad18-ground-candidate.kicad_pcb"
BLOCKER = "CODEC1.CODEC1_ADCVREF"
FIRST = (120.0500, 65.5700)
SECOND = (121.9740, 63.6751)


def xy(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA) or item.GetNetname() != BLOCKER
            or item.GetLayer() != pcbnew.F_Cu):
        continue
    endpoints = {tuple(round(value, 4) for value in xy(item.GetStart())),
                 tuple(round(value, 4) for value in xy(item.GetEnd()))}
    if endpoints in (
        {(120.0500, 65.5700), (120.0500, 65.0758)},
        {(120.0500, 65.0758), (120.5733, 65.0758)},
        {(120.5733, 65.0758), (121.9740, 63.6751)},
    ):
        board.Delete(item)

pad = next(
    item for item in board.FindFootprintByReference("U1").Pads()
    if item.GetNumber() == "18"
)
start = xy(pad.GetPosition())
goals = sorted(
    (math.dist(start, xy(item.GetPosition())), xy(item.GetPosition()))
    for item in board.GetTracks()
    if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == "GND"
)

grid.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.17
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
        print(f"Connected U1.18 to GND via at {goal}")
        break
    except RuntimeError as error:
        failure = error
else:
    raise RuntimeError(
        f"No U1.18 ground route after ADCVREF opening: {failure}"
    )

grid.LAYERS = (pcbnew.F_Cu,)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.17
grid.route(
    board, BLOCKER,
    (*FIRST, pcbnew.F_Cu), (121.7000, 63.9251, pcbnew.F_Cu),
    pad=7.0, step=0.05,
)
track = pcbnew.PCB_TRACK(board)
track.SetStart(pcbnew.VECTOR2I_MM(121.7000, 63.9251))
track.SetEnd(pcbnew.VECTOR2I_MM(*SECOND))
track.SetWidth(pcbnew.FromMM(0.12))
track.SetLayer(pcbnew.F_Cu)
track.SetNet(board.FindNet(BLOCKER))
board.Add(track)

# Only the two end chords pass the adjacent pads.  A 0.10 mm neck-down on
# those short approaches restores the full 0.10 mm clearance while leaving
# the rest of the analog-reference run at 0.12 mm.
for item in board.GetTracks():
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != BLOCKER
            or item.GetLayer() != pcbnew.F_Cu):
        continue
    endpoints = {
        tuple(round(value, 4) for value in xy(item.GetStart())),
        tuple(round(value, 4) for value in xy(item.GetEnd())),
    }
    if endpoints in (
        {(120.0500, 65.5700), (120.5000, 64.8251)},
        {(121.7000, 63.9251), (121.9740, 63.6751)},
    ):
        item.SetWidth(pcbnew.FromMM(0.10))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Wrote {OUTPUT.relative_to(ROOT)}")
