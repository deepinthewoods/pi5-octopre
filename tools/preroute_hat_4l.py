#!/usr/bin/env python3
"""Reserve the cost HAT's critical codec escapes before bulk autorouting."""

from pathlib import Path
import sys

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
if board.Tracks() and "--append-critical" not in sys.argv[1:]:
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

# Reserve every fine-pitch escape that the first bulk pass proved could be
# fenced in.  These are ordinary 0.50/0.30 mm through-via routes; reserving
# them here avoids any via-in-pad, blind-via, or filled-via fabrication option.
for net, start, goal, width, pad in (
    ("ADC_SD0_CODEC", (122.43, 68.85, pcbnew.F_Cu),
     (127.00, 71.825, pcbnew.B_Cu), 0.16, 8.0),
    ("BCLK", (137.45, 84.43, pcbnew.F_Cu),
     (123.15, 84.43, pcbnew.F_Cu), 0.16, 8.0),
    ("CODEC3_ROUT2", (124.63, 81.15, pcbnew.F_Cu),
     (147.55, 93.20, pcbnew.B_Cu), 0.20, 10.0),
    ("CODEC4.CODEC4_RIN2_AC", (141.475, 83.30, pcbnew.B_Cu),
     (149.95, 78.78, pcbnew.F_Cu), 0.20, 8.0),
    ("CODEC4_ROUT2", (138.93, 81.15, pcbnew.F_Cu),
     (147.55, 98.00, pcbnew.B_Cu), 0.20, 10.0),
    ("ADC_SD3_CODEC", (138.93, 83.85, pcbnew.F_Cu),
     (145.00, 84.325, pcbnew.F_Cu), 0.16, 8.0),
    ("CTRL_ADC_SWIO", (149.375, 81.1375, pcbnew.F_Cu),
     (157.00, 80.00, pcbnew.B_Cu), 0.16, 8.0),
    ("CODEC2.CODEC2_VMID", (136.05, 64.50, pcbnew.B_Cu),
     (136.10, 65.57, pcbnew.F_Cu), 0.20, 4.0),
    ("CODEC4.CODEC4_VMID", (136.05, 79.50, pcbnew.B_Cu),
     (136.10, 80.57, pcbnew.F_Cu), 0.20, 4.0),
    ("CODEC4.CODEC4_VREF", (138.93, 82.95, pcbnew.F_Cu),
     (140.50, 83.45, pcbnew.F_Cu), 0.20, 4.0),
    ("CODEC2.CODEC2_LIN2_FILTERED", (135.07, 66.15, pcbnew.F_Cu),
     (143.125, 66.70, pcbnew.B_Cu), 0.20, 8.0),
    ("MCLK_CODEC3", (121.35, 84.43, pcbnew.F_Cu),
     (140.825, 55.00, pcbnew.F_Cu), 0.16, 10.0),
    ("PI_5V", (108.37, 46.23, pcbnew.F_Cu),
     (110.91, 46.23, pcbnew.F_Cu), 0.30, 3.0),
):
    if net == "LRCK" and goal[:2] == (124.05, 84.43):
        transition = (124.50, 84.75)
        route(net, start, transition + (pcbnew.B_Cu,), width, 0.24, pad)
        local_router.add_track(
            board, net, pcbnew.F_Cu, transition, goal[:2]
        )
        continue
    if net == "CODEC3_ROUT2":
        transition = (147.00, 92.00)
        route(net, start, transition + (pcbnew.F_Cu,), width, 0.24, pad)
        route(net, transition + (pcbnew.B_Cu,), goal, width, 0.24, 3.0)
        continue
    route(net, start, goal, width, 0.24, pad)

if "--critical-only" in sys.argv[1:]:
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    print("Reserved HAT codec/clock critical paths")
    raise SystemExit(0)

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
    header = next(
        pad for ref, pad in pads
        if ref == "J4" or any(
            field.GetName() == "Path" and field.GetText() == "J_CONTROLS"
            for footprint in board.GetFootprints()
            if footprint.GetReference() == ref
            for field in footprint.GetFields()
        )
    )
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
    if any(isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == net
           for item in board.GetTracks()):
        route_header_branch_to_existing_via(number)
        return
    route(net,
          (header[0], header[1], pcbnew.In2_Cu),
          (array[0], array[1], pcbnew.B_Cu), 0.12, 0.24, 14.0, 0.05)


def route_header_branch_to_existing_via(number):
    """Join a header branch to a via already placed by its array branch.

    Channel 2's B-side array pad is too tightly enclosed to accept another
    via beside it.  Its array-to-ADC branch already transitions through In2,
    so reuse that plated connection instead of trying to drill at the pad.
    """
    net = f"CTRL_WIPER_{number:02d}"
    header, _, _ = controller_points[net]
    vias = [item for item in board.GetTracks()
            if isinstance(item, pcbnew.PCB_VIA) and item.GetNetname() == net]
    if not vias:
        raise RuntimeError(f"no existing transition via for {net}")
    via = min(vias, key=lambda item: (
        pcbnew.ToMM(item.GetPosition().x) - header[0]) ** 2
        + (pcbnew.ToMM(item.GetPosition().y) - header[1]) ** 2
    )
    point = via.GetPosition()
    route(net,
          (header[0], header[1], pcbnew.In2_Cu),
          (pcbnew.ToMM(point.x), pcbnew.ToMM(point.y), pcbnew.In2_Cu),
          0.12, 0.24, 14.0, 0.05)


for number in (8, 7, 6, 5, 4, 3):
    route_array_branch(number)
    route_header_branch(number)

# Channel 2's compact-array pad must escape before channel 1 claims its nearby
# corridor, while channel 1's long header branch needs priority over channel 2.
route_array_branch(2)
route_array_branch(1)
route_header_branch(1)
route_header_branch_to_existing_via(2)

for number in (9, 10, 11, 12, 13, 14, 15, 16):
    route_array_branch(number)
    route_header_branch(number)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Reserved four-layer HAT critical paths and 16-channel controller bus")
