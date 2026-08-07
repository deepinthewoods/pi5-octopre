#!/usr/bin/env python3
"""Close the cost HAT's local four-layer autoroute gaps and edge escape."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
local_router.LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
local_router.TRACK_CLEARANCE_MARGIN = 0.28
local_router.VIA_CLEARANCE_MARGIN = 0.38


def route(net, start, goal, width, pad=6.0, margin=0.24):
    local_router.TRACK_WIDTH = width
    local_router.TRACK_CLEARANCE_MARGIN = margin
    local_router.route(board, net, start, goal, pad=pad, step=0.025)


def add_track(net_name, layer, start, end, width):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net_name))
    board.Add(track)


def add_via(net_name, position, diameter=0.50, drill=0.30):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


# Clear the three tracks crossing directly under LRCK, use one 0.20 mm tented
# transition in the LRCK pad, then restore those trunks around it.
crossings_removed = 0
for item in list(board.GetTracks()):
    if isinstance(item, pcbnew.PCB_VIA):
        continue
    endpoints = (item.GetStart(), item.GetEnd())
    crossing = (
        (item.GetNetname() == "CODEC_3V3_HP"
         and item.GetLayer() == pcbnew.B_Cu
         and endpoints == (pcbnew.VECTOR2I_MM(123.25, 70.50),
                            pcbnew.VECTOR2I_MM(121.7279, 68.9779)))
        or (item.GetNetname() == "CODEC1_I2C_SCL"
            and item.GetLayer() == pcbnew.In2_Cu
            and endpoints == (pcbnew.VECTOR2I_MM(121.9894, 73.9804),
                               pcbnew.VECTOR2I_MM(121.9894, 60.7613)))
        or (item.GetNetname() == "CODEC3_I2C_SDA"
            and item.GetLayer() == pcbnew.In2_Cu
            and endpoints == (pcbnew.VECTOR2I_MM(121.7356, 73.9206),
                               pcbnew.VECTOR2I_MM(121.7356, 60.668)))
    )
    if crossing:
        board.Delete(item)
        crossings_removed += 1
if crossings_removed != 3:
    raise RuntimeError(f"expected three LRCK crossings, found {crossings_removed}")
add_via("LRCK_CODEC1_SOURCE", (121.85, 69.43),
        diameter=0.40, drill=0.20)
route("LRCK_CODEC1_SOURCE",
      (121.85, 69.43, pcbnew.In2_Cu),
      (135.875, 73.60, pcbnew.F_Cu), 0.16, pad=8.0, margin=0.16)
route("CODEC_3V3_HP",
      (123.25, 70.50, pcbnew.B_Cu),
      (121.7279, 68.9779, pcbnew.B_Cu), 0.30, pad=4.0, margin=0.24)
route("CODEC1_I2C_SCL",
      (121.9894, 73.9804, pcbnew.In2_Cu),
      (121.9894, 60.7613, pcbnew.In2_Cu), 0.12, pad=5.0, margin=0.16)
route("CODEC3_I2C_SDA",
      (121.7356, 73.9206, pcbnew.In2_Cu),
      (121.7356, 60.668, pcbnew.In2_Cu), 0.12, pad=5.0, margin=0.16)

# Replace the PI_3V3 section that Freerouting placed in the lower edge strip.
removed = 0
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "PI_3V3"
            and item.GetLayer() == pcbnew.In2_Cu
            and max(pcbnew.ToMM(item.GetStart().y),
                    pcbnew.ToMM(item.GetEnd().y)) > 99.5):
        board.Delete(item)
        removed += 1
if removed != 3:
    raise RuntimeError(f"expected three PI_3V3 edge segments, found {removed}")

route("PI_3V3",
      (126.2177, 94.9426, pcbnew.In2_Cu),
      (152.3483, 95.6778, pcbnew.In2_Cu), 0.30, pad=5.0, margin=0.28)
route("CODEC_3V3_D",
      (132.35, 85.50, pcbnew.B_Cu),
      (134.9644, 85.7222, pcbnew.F_Cu), 0.30, pad=3.0, margin=0.32)
# LOUT2 consumes the only surface escape between the adjacent QFN pads. ROUT2
# therefore uses one 0.20 mm tented transition in its pad and immediately
# leaves on the back. This avoids the premium design's 0.15 mm via process.
add_via("CODEC1_ROUT2", (122.43, 66.15), diameter=0.40, drill=0.20)
route("CODEC1_ROUT2",
      (122.43, 66.15, pcbnew.B_Cu),
      (124.90, 92.50, pcbnew.F_Cu), 0.12, pad=10.0, margin=0.16)

# Adjacent same-net control-power header pins are most robustly linked directly.
add_track("CONTROL_3V3", pcbnew.F_Cu,
          (160.50, 66.0), (163.04, 66.0), 0.30)

route("CTRL_WIPER_04",
      (131.1537, 96.6912, pcbnew.B_Cu),
      (163.04, 71.08, pcbnew.B_Cu), 0.12, pad=5.0, margin=0.20)
route("I2C_ROOT_SDA",
      (140.1665, 93.1612, pcbnew.B_Cu),
      (148.0, 97.50, pcbnew.F_Cu), 0.12, pad=4.0, margin=0.20)

# Join the top/bottom ground pours at a clear point between the two audio jacks.
via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(103.0, 75.0))
via.SetWidth(pcbnew.FromMM(0.60))
via.SetDrill(pcbnew.FromMM(0.30))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(board.FindNet("GND"))
board.Add(via)

# FID2's generated location is inside the dense Pi-header escape field.
board.FindFootprintByReference("FID2").SetPosition(
    pcbnew.VECTOR2I_MM(104.0, 70.0)
)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Completed four-layer HAT local routes")
