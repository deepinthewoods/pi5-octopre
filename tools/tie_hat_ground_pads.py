#!/usr/bin/env python3
"""Give two isolated surface-ground pads explicit paths to the In1 plane."""

import shutil
from pathlib import Path

import pcbnew

import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
BACKUP_PATH = LAYOUT / "layout_before_ground_ties.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"

router.LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
router.TRACK_WIDTH = 0.16
router.TRACK_CLEARANCE_MARGIN = 0.18
router.VIA_DIAMETER = 0.35
router.VIA_DRILL = 0.15
router.VIA_CLEARANCE_MARGIN = 0.28

board = pcbnew.LoadBoard(str(BOARD_PATH))
shutil.copy2(BOARD_PATH, BACKUP_PATH)

# C6.2 sits in a small F.Cu pour pocket; take it to a through-ground via that
# already lands on the solid In1 reference plane.
router.route(
    board,
    "GND",
    (119.5750, 71.9000, pcbnew.F_Cu),
    (122.5000, 71.3000, pcbnew.F_Cu),
    pad=4.0,
    step=0.025,
)

# U4.13 faces the broad ground pad of C84 across a clear 0.74 mm channel. A
# direct neck is more robust here than asking the grid router to leave the
# codec pad's elongated courtyard.
gnd = board.FindNet("GND")
track = pcbnew.PCB_TRACK(board)
track.SetStart(pcbnew.VECTOR2I_MM(138.9300, 81.6000))
track.SetEnd(pcbnew.VECTOR2I_MM(140.5000, 81.5500))
track.SetLayer(pcbnew.F_Cu)
track.SetWidth(pcbnew.FromMM(0.12))
track.SetNet(gnd)
board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
print("Installed explicit plane ties for C6.2 and U4.13")
