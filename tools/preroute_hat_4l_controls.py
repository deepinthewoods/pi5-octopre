#!/usr/bin/env python3
"""Reserve the complete low-speed HAT control corridor on a fresh placement."""

from pathlib import Path

import pcbnew
import route_hat_remaining as router


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
if board.Tracks():
    raise RuntimeError("preroute_hat_4l_controls.py needs the fresh placement")

router.LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
router.VIA_DIAMETER = 0.50
router.VIA_DRILL = 0.30
router.VIA_CLEARANCE_MARGIN = 0.35


def route(net, start, goal, width=0.12, margin=0.24, pad=12.0,
          step=0.05):
    router.TRACK_WIDTH = width
    router.TRACK_CLEARANCE_MARGIN = margin
    router.route(board, net, start, goal, pad=pad, step=step)


power = pcbnew.PCB_TRACK(board)
power.SetStart(pcbnew.VECTOR2I_MM(160.50, 66.0))
power.SetEnd(pcbnew.VECTOR2I_MM(163.04, 66.0))
power.SetWidth(pcbnew.FromMM(0.30))
power.SetLayer(pcbnew.F_Cu)
power.SetNet(board.FindNet("CONTROL_3V3"))
board.Add(power)

points = {}
for number in range(1, 17):
    net = f"CTRL_WIPER_{number:02d}"
    pads = [(footprint.GetReference(), pad)
            for footprint in board.GetFootprints() for pad in footprint.Pads()
            if pad.GetNetname() == net]
    if len(pads) != 3:
        raise RuntimeError(f"expected three pads for {net}, found {len(pads)}")
    header = next(pad for reference, pad in pads if reference == "J4")
    array = next(pad for reference, pad in pads if reference.startswith("C"))
    adc = next(pad for reference, pad in pads if reference.startswith("U"))

    def xy(pad):
        position = pad.GetPosition()
        return pcbnew.ToMM(position.x), pcbnew.ToMM(position.y)

    points[net] = (xy(header), xy(array), xy(adc))


def array_branch(number):
    net = f"CTRL_WIPER_{number:02d}"
    _, array, adc = points[net]
    route(net, array + (pcbnew.B_Cu,), adc + (pcbnew.B_Cu,), pad=8.0)


def header_branch(number):
    net = f"CTRL_WIPER_{number:02d}"
    header, array, _ = points[net]
    vias = [item for item in board.GetTracks()
            if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == net]
    if vias:
        via = min(vias, key=lambda item: (
            pcbnew.ToMM(item.GetPosition().x) - header[0]) ** 2
            + (pcbnew.ToMM(item.GetPosition().y) - header[1]) ** 2
        )
        position = via.GetPosition()
        goal = (pcbnew.ToMM(position.x), pcbnew.ToMM(position.y),
                pcbnew.In2_Cu)
    else:
        goal = array + (pcbnew.B_Cu,)
    route(net, header + (pcbnew.In2_Cu,), goal, pad=14.0)


for number in (8, 7, 6, 5, 4, 3):
    array_branch(number)
    header_branch(number)
array_branch(2)
array_branch(1)
header_branch(1)
header_branch(2)
for number in (9, 10, 11, 12, 13, 14, 15, 16):
    array_branch(number)
    header_branch(number)

pcbnew.SaveBoard(str(PATH), board)
print("Reserved the complete 16-channel HAT control corridor")
