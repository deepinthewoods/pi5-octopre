#!/usr/bin/env python3
"""Reserve the cost HAT's critical codec escapes before bulk autorouting."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
if board.Tracks():
    raise RuntimeError("preroute_hat_4l.py requires the fresh placed board")
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(
    pcbnew.FromMM(0.10)
)
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetTrackWidth(
    pcbnew.FromMM(0.12)
)

local_router.LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
local_router.VIA_DIAMETER = 0.50
local_router.VIA_DRILL = 0.30
local_router.VIA_CLEARANCE_MARGIN = 0.35


def route(net, start, goal, width, margin, pad, step=0.025):
    local_router.TRACK_WIDTH = width
    local_router.TRACK_CLEARANCE_MARGIN = margin
    local_router.route(board, net, start, goal, pad=pad, step=step)


# Route the codec-source clock before BCLK/DAC and the power fanouts can fence
# in its 0.45 mm-pitch pad. In1 remains untouched as the reference plane.
route("LRCK_CODEC1_SOURCE",
      (121.85, 69.43, pcbnew.F_Cu),
      (135.875, 73.60, pcbnew.F_Cu), 0.16, 0.24, 8.0)

# Reserve the fourth codec-1 output escape as a narrow, low-impedance trace.
# Once beyond the QFN field it can use the full four-layer route space.
route("CODEC1_ROUT2",
      (122.43, 66.15, pcbnew.F_Cu),
      (124.90, 92.50, pcbnew.F_Cu), 0.12, 0.24, 10.0)

# Pins 1 and 2 intentionally share the filtered controller supply.
track = pcbnew.PCB_TRACK(board)
track.SetStart(pcbnew.VECTOR2I_MM(160.50, 66.0))
track.SetEnd(pcbnew.VECTOR2I_MM(163.04, 66.0))
track.SetWidth(pcbnew.FromMM(0.30))
track.SetLayer(pcbnew.F_Cu)
track.SetNet(board.FindNet("CONTROL_3V3"))
board.Add(track)

# Reserve the complete low-speed controller bus before the bulk router can
# fence in the bottom-side filter arrays.  Every transition is an ordinary
# 0.50/0.30 mm mechanically drilled via; In1 remains an uninterrupted GND
# reference plane.
local_router.VIA_DIAMETER = 0.50
local_router.VIA_DRILL = 0.30
local_router.VIA_CLEARANCE_MARGIN = 0.35

controller_points = {}
for number in range(1, 17):
    net = f"CTRL_WIPER_{number:02d}"
    pads = [
        (footprint.GetReference(), pad)
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        if pad.GetNetname() == net
    ]
    if len(pads) != 3:
        raise RuntimeError(f"expected three pads for {net}, found {len(pads)}")
    header = next(pad for ref, pad in pads if ref == "J2")
    array = next(pad for ref, pad in pads if ref.startswith("C"))
    adc = next(pad for ref, pad in pads if ref.startswith("U"))

    def position(pad):
        point = pad.GetPosition()
        return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)

    controller_points[net] = (
        position(header), position(array), position(adc)
    )

# Route the middle, most constrained channels first.  The outer channels then
# have more freedom to take the perimeter corridors.
def route_array_branch(number):
    net = f"CTRL_WIPER_{number:02d}"
    _, array, adc = controller_points[net]
    route(net,
          (array[0], array[1], pcbnew.B_Cu),
          (adc[0], adc[1], pcbnew.B_Cu), 0.12, 0.24, 8.0, 0.05)


def route_header_branch(number):
    net = f"CTRL_WIPER_{number:02d}"
    header, array, _ = controller_points[net]
    route(net,
          (header[0], header[1], pcbnew.In2_Cu),
          (array[0], array[1], pcbnew.B_Cu), 0.12, 0.24, 14.0, 0.05)


for number in (8, 7, 6, 5, 4, 3):
    route_array_branch(number)
    route_header_branch(number)

# Channel 2's compact-array pad must escape before channel 1 claims its nearby
# corridor, while channel 1's long header branch needs priority over channel 2.
route_array_branch(2)
route_array_branch(1)
route_header_branch(1)
route_header_branch(2)

for number in (9, 10, 11, 12, 13, 14, 15, 16):
    route_array_branch(number)
    route_header_branch(number)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Reserved four-layer HAT critical paths and 16-channel controller bus")
