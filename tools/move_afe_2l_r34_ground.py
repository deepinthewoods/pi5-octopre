#!/usr/bin/env python3
"""Move R34 onto the main B.Cu ground pour and reconnect its signal pad."""

from pathlib import Path
import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
footprint = board.FindFootprintByReference("R34")
old_signal = next(p for p in footprint.Pads() if p.GetNetname() == "CH6.CH6_AC_OUT")
old_position = old_signal.GetPosition()
starts = []
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "CH6.CH6_AC_OUT"
            and (item.GetStart() == old_position or item.GetEnd() == old_position)):
        starts.append(item.GetEnd() if item.GetStart() == old_position else item.GetStart())
        board.Delete(item)
if len(starts) != 1:
    raise RuntimeError(f"expected one R34 signal segment, found {len(starts)}")

footprint.SetPosition(pcbnew.VECTOR2I_MM(123.0, 85.0))
footprint.SetOrientationDegrees(0)
new_signal = next(p for p in footprint.Pads() if p.GetNetname() == "CH6.CH6_AC_OUT")
router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
router.TRACK_WIDTH = 0.20
router.TRACK_CLEARANCE_MARGIN = 0.35
router.VIA_CLEARANCE_MARGIN = 0.45
start = starts[0]
goal = new_signal.GetPosition()
router.route(
    board,
    "CH6.CH6_AC_OUT",
    (pcbnew.ToMM(start.x), pcbnew.ToMM(start.y), pcbnew.B_Cu),
    (pcbnew.ToMM(goal.x), pcbnew.ToMM(goal.y), pcbnew.B_Cu),
    pad=4.0,
    step=0.025,
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Moved R34 to the main B.Cu ground pour")
