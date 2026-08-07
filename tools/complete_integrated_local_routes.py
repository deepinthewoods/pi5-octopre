#!/usr/bin/env python3
"""Complete the three codec-local nets left by the integrated bulk route."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def track(net_name, start, end, layer=pcbnew.F_Cu, width=0.15):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(mm(*start))
    item.SetEnd(mm(*end))
    item.SetWidth(pcbnew.FromMM(width))
    item.SetLayer(layer)
    item.SetNet(board.FindNet(net_name))
    board.Add(item)


def via(net_name, point, diameter=0.50, drill=0.25):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(mm(*point))
    item.SetWidth(pcbnew.FromMM(diameter))
    item.SetDrill(pcbnew.FromMM(drill))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(board.FindNet(net_name))
    board.Add(item)


# Codec 1 VMID: short front-side dogleg between U5 pin 20 and its local bulk
# capacitor.  C50 is already joined to the high-frequency capacitor C49.
net = "CODEC1.CODEC1_VMID"
track(net, (179.600, 125.070), (180.000, 124.670))
track(net, (180.000, 124.670), (181.325, 122.800))

# Codec 2 RIN2: escape the QFN to the west, change layers, and rejoin the
# existing C69/R79 branch below the capacitor.
net = "CODEC2.CODEC2_RIN2_FILTERED"
track(net, (195.650, 125.070), (194.850, 125.070))
via(net, (194.850, 125.070))
track(net, (194.850, 125.070), (200.500, 132.300), pcbnew.B_Cu)
track(net, (200.500, 132.300), (206.300, 132.300), pcbnew.B_Cu)
via(net, (206.300, 132.300))
track(net, (206.300, 132.300), (206.300, 131.575))

# Codec 4 RIN2 uses the same local escape and joins the existing branch at its
# already-routed bottom-layer via beside R87.
net = "CODEC4.CODEC4_RIN2_FILTERED"
track(net, (195.650, 140.070), (194.850, 140.070))
via(net, (194.850, 140.070))
track(net, (194.850, 140.070), (201.000, 146.000), pcbnew.B_Cu)
track(net, (201.000, 146.000), (208.8494, 140.300), pcbnew.B_Cu)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Added three codec-local completion routes")
