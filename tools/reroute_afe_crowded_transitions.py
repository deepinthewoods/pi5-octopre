#!/usr/bin/env python3
"""Reroute AFE cross-layer transitions with full obstacle search."""

from pathlib import Path
import pcbnew
import route_hat_remaining as router

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

for net, start, goal in (
    ("VREF", (148.0, 89.3269, pcbnew.B_Cu),
              (148.0, 89.5, pcbnew.F_Cu)),
    ("U1_OUT2", (118.975, 71.1, pcbnew.B_Cu),
                  (118.975, 71.1, pcbnew.F_Cu)),
    ("U2_OUT7", (159.675, 84.79, pcbnew.B_Cu),
                  (159.73, 84.89, pcbnew.F_Cu)),
    ("MONO_OUT", (169.0, 93.825, pcbnew.B_Cu),
                  (169.0, 94.225, pcbnew.F_Cu)),
):
    router.route(board, net, start, goal, pad=10.0, step=0.05)
    pcbnew.SaveBoard(str(PATH), board)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: rerouted four crowded transitions")
