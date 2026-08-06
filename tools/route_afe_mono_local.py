#!/usr/bin/env python3
"""Route the compact bottom-side mono op-amp network deterministically."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))


def add_track(net_name, points, width=0.16):
    net = board.FindNet(net_name)
    for start, end in zip(points, points[1:]):
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(pcbnew.VECTOR2I_MM(*start))
        item.SetEnd(pcbnew.VECTOR2I_MM(*end))
        item.SetWidth(pcbnew.FromMM(width))
        item.SetLayer(pcbnew.B_Cu)
        item.SetNet(net)
        board.Add(item)


local_nets = {
    "MONO_SUM_NODE", "MONO_PHASE_NODE", "MONO_SUM_INVERTED",
    "MONO_BUFFERED",
}
for item in list(board.GetTracks()):
    if item.GetNetname() in local_nets:
        board.Remove(item)

# Inverting summer: a bus just below the eight summing resistors.  Each pad-2
# drops directly to the bus, keeping clear of the pad-1 channel taps.
sum_pads = (116.825, 121.825, 126.825, 131.825,
            136.825, 141.825, 146.825)
for x in sum_pads:
    add_track("MONO_SUM_NODE", ((x, 87.0), (x, 88.5)))
add_track("MONO_SUM_NODE", ((sum_pads[0], 88.5), (sum_pads[-1], 88.5)))
add_track("MONO_SUM_NODE", ((146.825, 88.5), (146.825, 91.5),
                             (151.825, 91.5), (151.825, 90.0)))
add_track("MONO_SUM_NODE", ((112.635, 77.475), (114.5, 79.0),
                             (114.5, 88.5), (116.825, 88.5)))
add_track("MONO_SUM_NODE", ((108.5, 69.675), (106.5, 71.0),
                             (106.5, 76.0), (112.635, 77.475)))

# Phase-restoration amplifier local feedback/input networks.
add_track("MONO_PHASE_NODE", ((111.365, 72.525), (110.0, 74.175),
                               (108.5, 74.175), (108.5, 78.675)))
add_track("MONO_SUM_INVERTED", ((108.5, 71.325), (106.0, 71.325),
                                 (106.0, 75.825), (108.5, 75.825)))
add_track("MONO_SUM_INVERTED", ((108.5, 75.825), (111.0, 75.825),
                                 (113.905, 77.475)))
add_track("MONO_BUFFERED", ((112.635, 72.525), (115.5, 74.5),
                             (115.5, 82.0), (112.0, 84.325)))
add_track("MONO_BUFFERED", ((108.5, 80.325), (115.5, 80.325)))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
print("AFE: routed the mono local network on B.Cu")
