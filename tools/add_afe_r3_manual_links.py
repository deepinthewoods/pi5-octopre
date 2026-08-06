#!/usr/bin/env python3
"""Add the four short AFE links that terminate on cross-layer track stubs."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))


def track(net_name, layer, points):
    net = board.FindNet(net_name)
    for start, end in zip(points, points[1:]):
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(pcbnew.VECTOR2I_MM(*start))
        item.SetEnd(pcbnew.VECTOR2I_MM(*end))
        item.SetWidth(pcbnew.FromMM(0.16))
        item.SetLayer(layer)
        item.SetNet(net)
        board.Add(item)


def via(net_name, point):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*point))
    item.SetWidth(pcbnew.FromMM(0.60))
    item.SetDrill(pcbnew.FromMM(0.30))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(board.FindNet(net_name))
    board.Add(item)


via("SIG_CH2", (118.04, 78.70))
track("SIG_CH2", pcbnew.B_Cu, ((118.04, 78.70), (120.54, 81.20)))

track("MONO_ISOLATED", pcbnew.B_Cu,
      ((160.80, 97.975), (161.20, 98.175)))

via("MONO_SUM_NODE", (135.825, 87.50))
track("MONO_SUM_NODE", pcbnew.B_Cu,
      ((135.825, 87.50), (136.625, 87.10)))

via("MONO_PHASE_NODE", (109.00, 78.475))
track("MONO_PHASE_NODE", pcbnew.B_Cu,
      ((109.00, 78.475), (108.50, 78.675)))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: added four short cross-layer completion links")
