#!/usr/bin/env python3
"""Remove redundant autorouter branches and relocate three crowded vias."""

from pathlib import Path
import math
import pcbnew

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards/AFE/layout/layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
items = list(board.GetTracks())


def xy(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def near(a, b, tolerance=0.01):
    return math.dist(a, b) < tolerance


def track(net, layer, a, b):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*a))
    item.SetEnd(pcbnew.VECTOR2I_MM(*b))
    item.SetWidth(pcbnew.FromMM(0.16))
    item.SetLayer(layer)
    item.SetNet(board.FindNet(net))
    board.Add(item)


def via(net, at):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*at))
    item.SetWidth(pcbnew.FromMM(0.60))
    item.SetDrill(pcbnew.FromMM(0.30))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(board.FindNet(net))
    board.Add(item)


remove = []
for item in items:
    net = item.GetNetname()
    if net == "MONO_SUM_INVERTED":
        remove.append(item)
        continue
    if isinstance(item, pcbnew.PCB_VIA):
        at = xy(item.GetPosition())
        if ((net == "MONO_OUT" and near(at, (169.0, 94.225)))
                or (net == "VREF" and near(at, (148.0, 89.5)))
                or (net == "U2_OUT7" and near(at, (159.73, 84.89)) )):
            remove.append(item)
        continue
    if not isinstance(item, pcbnew.PCB_TRACK):
        continue
    a, b = xy(item.GetStart()), xy(item.GetEnd())
    # Remove the redundant VREF spur between the already-connected B.Cu trunk
    # and TP11; the test point itself is already on the F.Cu VREF network.
    if (net == "VREF" and item.GetLayer() == pcbnew.B_Cu
            and min(a[0], b[0]) >= 147.95 and max(a[0], b[0]) <= 149.55
            and min(a[1], b[1]) >= 86.25 and max(a[1], b[1]) <= 89.55):
        remove.append(item)
    if (net == "VREF" and near(a, (148.0, 89.3269)) and near(b, (148.0, 89.5))) or (
            net == "VREF" and near(b, (148.0, 89.3269)) and near(a, (148.0, 89.5))):
        remove.append(item)
    if net == "U2_OUT7" and (near(a, (159.73, 84.89)) or near(b, (159.73, 84.89))):
        # Remove only the short B.Cu repair link; retain the original F.Cu
        # output trace that starts at the op-amp pad.
        if item.GetLayer() == pcbnew.B_Cu:
            remove.append(item)
    if net == "MONO_OUT" and item.GetLayer() == pcbnew.B_Cu and (
            near(a, (169.0, 94.225)) or near(b, (169.0, 94.225))):
        remove.append(item)

unique = []
for item in remove:
    if not any(item == prior for prior in unique):
        unique.append(item)
for item in unique:
    board.Remove(item)

# Compact bottom-side local network; it connects the two resistors directly to
# U3 without crossing the channel-2 summer branch.
track("MONO_SUM_INVERTED", pcbnew.B_Cu, (108.5, 71.325), (106.0, 71.325))
track("MONO_SUM_INVERTED", pcbnew.B_Cu, (106.0, 71.325), (106.0, 75.825))
track("MONO_SUM_INVERTED", pcbnew.B_Cu, (106.0, 75.825), (108.5, 75.825))
track("MONO_SUM_INVERTED", pcbnew.B_Cu, (108.5, 75.825), (111.0, 75.825))
track("MONO_SUM_INVERTED", pcbnew.B_Cu, (111.0, 75.825), (113.905, 77.475))

# Relocate vias away from parallel routes.
track("MONO_OUT", pcbnew.F_Cu, (169.0, 94.225), (169.0, 93.825))
via("MONO_OUT", (169.0, 93.825))
track("U2_OUT7", pcbnew.B_Cu, (159.675, 84.79), (160.50, 84.89))
via("U2_OUT7", (160.50, 84.89))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: removed redundant branches and relocated crowded vias")
