#!/usr/bin/env python3
"""Open the U10 ground pocket and reroute its enclosing I2C clock branch."""

from pathlib import Path
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "ground-pad-islands-candidate.kicad_pcb"
OUTPUT = LAYOUT / "u10-ground-candidate.kicad_pcb"
SCL = "CODEC4_I2C_SCL"


def xy(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

# The F.Cu SCL fan-out closes a narrow loop around U10.12.  Retain its
# existing inner-layer trunk and transition via, and rebuild only the surface
# branch after the ground pad has a route out of the loop.
scl_surface = []
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == SCL
            and item.GetLayer() == pcbnew.F_Cu):
        scl_surface.append((xy(item.GetStart()), xy(item.GetEnd()),
                            pcbnew.ToMM(item.GetWidth())))
        board.Delete(item)

u10_ground = next(
    pad for pad in board.FindFootprintByReference("U10").Pads()
    if pad.GetNumber() == "12"
)
ground_goal = min(
    (
        item for item in board.GetTracks()
        if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == "GND"
    ),
    key=lambda item: __import__("math").dist(
        xy(item.GetPosition()), xy(u10_ground.GetPosition())
    ),
)

grid.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.20
grid.VIA_DIAMETER = 0.40
grid.VIA_DRILL = 0.20
grid.VIA_CLEARANCE_MARGIN = 0.30
grid.MAX_VISITED = 1_200_000
grid.route(
    board,
    "GND",
    (*xy(u10_ground.GetPosition()), pcbnew.F_Cu),
    (*xy(ground_goal.GetPosition()), pcbnew.F_Cu),
    pad=6.0,
    step=0.05,
)

# Restore the verified I2C branch so DRC identifies only the small portion
# that must move around the new ground escape.
for first, second, width in scl_surface:
    endpoints = {tuple(round(value, 4) for value in first),
                 tuple(round(value, 4) for value in second)}
    if endpoints in (
        {(130.9286, 50.8683), (132.3035, 52.2432)},
        {(132.3035, 52.2432), (132.3035, 53.5909)},
    ):
        continue
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(pcbnew.F_Cu)
    track.SetNet(board.FindNet(SCL))
    board.Add(track)

grid.LAYERS = (pcbnew.F_Cu,)
grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.20
grid.route(
    board,
    SCL,
    (130.9286, 50.8683, pcbnew.F_Cu),
    (132.3035, 53.5909, pcbnew.F_Cu),
    pad=6.0,
    step=0.05,
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Wrote {OUTPUT.relative_to(ROOT)}")
