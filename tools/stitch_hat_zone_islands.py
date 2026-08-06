#!/usr/bin/env python3
"""Place the five reviewed front/back GND-island stitching vias.

The previous implementation searched the current filled geometry.  That made
the result sensitive to KiCad's zone tessellation and could select unsafe
sites after an unrelated refill.  These sites were checked against the final
R1 routing and, together with ``finish_hat_copper.py``, stitch every retained
front/back ground island to the continuous In1 ground plane.
"""

from pathlib import Path
import argparse
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
parser = argparse.ArgumentParser()
parser.add_argument("board", nargs="?", type=Path, default=DEFAULT_BOARD_PATH)
args = parser.parse_args()
BOARD_PATH = args.board
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")
sites = (
    (122.6755, 71.8687),
    (128.6702, 83.2571),
    (133.5045, 84.2942),
    (133.6002, 55.8984),
    (144.0248, 65.6857),
)
existing = {
    (round(pcbnew.ToMM(item.GetPosition().x), 4),
     round(pcbnew.ToMM(item.GetPosition().y), 4))
    for item in board.GetTracks() if isinstance(item, pcbnew.PCB_VIA)
}
added = 0
for x, y in sites:
    if (round(x, 4), round(y, 4)) in existing:
        continue
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(x, y))
    via.SetWidth(pcbnew.FromMM(0.45))
    via.SetDrill(pcbnew.FromMM(0.20))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    board.Add(via)
    added += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added {added} of five reviewed GND-island stitching vias")
