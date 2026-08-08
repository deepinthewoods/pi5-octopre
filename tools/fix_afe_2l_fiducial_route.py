#!/usr/bin/env python3
"""Jog the one AFE breakout trace that crosses FID2's clearance."""

from pathlib import Path
import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
net = board.FindNet("PICKUP_BREAKOUT_4")
start = pcbnew.VECTOR2I_MM(169.4149, 70.5015)
end = pcbnew.VECTOR2I_MM(180.2967, 81.3833)
removed = 0
detour = pcbnew.VECTOR2I_MM(176.0, 70.5015)
for item in list(board.GetTracks()):
    endpoints = (item.GetStart(), item.GetEnd())
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "PICKUP_BREAKOUT_4"
            and ((endpoints == (start, end) or endpoints == (end, start))
                 or detour in endpoints)):
        board.Delete(item)
        removed += 1
if removed not in (1, 2):
    raise RuntimeError(f"expected one original or two detour segments, found {removed}")

router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
router.TRACK_WIDTH = 0.16
router.TRACK_CLEARANCE_MARGIN = 0.32
router.VIA_CLEARANCE_MARGIN = 0.40
router.route(
    board,
    "PICKUP_BREAKOUT_4",
    (pcbnew.ToMM(start.x), pcbnew.ToMM(start.y), pcbnew.F_Cu),
    (pcbnew.ToMM(end.x), pcbnew.ToMM(end.y), pcbnew.F_Cu),
    pad=12.0,
    step=0.05,
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("Routed PICKUP_BREAKOUT_4 around FID2")
