#!/usr/bin/env python3
"""Connect the eleven routed HAT ground-pad pockets to the stitched plane."""

from pathlib import Path
import math
import shutil

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "layout.kicad_pcb"
OUTPUT = LAYOUT / "ground-pad-islands-candidate.kicad_pcb"
PADS = (
    ("C52", "2"),
    ("C95", "1"),
    ("C42", "2"),
    ("C60", "2"),
    ("U10", "12"),
    ("U3", "4"),
    ("U2", "26"),
    ("U3", "6"),
    ("U3", "13"),
    ("U1", "18"),
    ("U2", "18"),
)


def xy(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


shutil.copy2(SOURCE, OUTPUT)
shutil.copy2(LAYOUT / "layout.kicad_pro", OUTPUT.with_suffix(".kicad_pro"))
board = pcbnew.LoadBoard(str(OUTPUT))

grid.TRACK_WIDTH = 0.12
grid.TRACK_CLEARANCE_MARGIN = 0.17
grid.VIA_DIAMETER = 0.40
grid.VIA_DRILL = 0.20
grid.VIA_CLEARANCE_MARGIN = 0.30
grid.MAX_VISITED = 900_000

for reference, number in PADS:
    footprint = board.FindFootprintByReference(reference)
    pad = next(item for item in footprint.Pads() if item.GetNumber() == number)
    start_xy = xy(pad.GetPosition())
    layer = footprint.GetLayer()
    other_surface = pcbnew.B_Cu if layer == pcbnew.F_Cu else pcbnew.F_Cu
    grid.LAYERS = (layer, pcbnew.In1_Cu, pcbnew.In2_Cu, other_surface)
    ground_vias = sorted(
        (
            math.dist(start_xy, xy(item.GetPosition())),
            xy(item.GetPosition()),
        )
        for item in board.GetTracks()
        if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == "GND"
    )
    failure = None
    for _, goal_xy in ground_vias[:12]:
        try:
            grid.route(
                board,
                "GND",
                (*start_xy, layer),
                (*goal_xy, layer),
                pad=5.0,
                step=0.05,
            )
            print(f"Connected {reference}.{number} to GND via at {goal_xy}")
            pcbnew.SaveBoard(str(OUTPUT), board)
            break
        except RuntimeError as error:
            failure = error
    else:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(OUTPUT), board)
        raise RuntimeError(
            f"No surface route found for {reference}.{number}: {failure}"
        )

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(OUTPUT), board)
print(f"Wrote {OUTPUT.relative_to(ROOT)}")
