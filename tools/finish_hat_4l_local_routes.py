#!/usr/bin/env python3
"""Finish the remaining point-to-point routes on the cost-reduced HAT."""

from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
local_router.LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
local_router.VIA_DIAMETER = 0.50
local_router.VIA_DRILL = 0.30
local_router.VIA_CLEARANCE_MARGIN = 0.35


def route(net, start, goal, width, margin=0.30, pad=6.0):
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


def add_via(net_name, position, diameter=0.40, drill=0.20):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net_name))
    board.Add(via)


# Pull the controller-4 transition inward from the rounded right board edge.
old = pcbnew.VECTOR2I_MM(164.5544, 71.9997)
new = pcbnew.VECTOR2I_MM(164.40, 71.9997)
changed = 0
for item in board.GetTracks():
    if item.GetNetname() != "CTRL_WIPER_04":
        continue
    if isinstance(item, pcbnew.PCB_VIA) and item.GetPosition() == old:
        item.SetPosition(new)
        changed += 1
    elif not isinstance(item, pcbnew.PCB_VIA):
        if item.GetStart() == old:
            item.SetStart(new)
            changed += 1
        if item.GetEnd() == old:
            item.SetEnd(new)
            changed += 1
if changed != 3:
    raise RuntimeError(f"expected three edge-route adjustments, found {changed}")

# The analog rail already terminates immediately beside the QFN pad. Complete
# that dogbone directly instead of asking the grid router to leave the pad.
add_track("CODEC_3V3_A", pcbnew.F_Cu,
          (120.95, 65.57), (120.748, 65.9931), 0.12)
add_via("CODEC_3V3_A", (120.748, 65.9931))
sig1_removed = 0
for item in list(board.GetTracks()):
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "SIG_CH1"
            and item.GetLayer() == pcbnew.B_Cu
            and item.HitTest(pcbnew.VECTOR2I_MM(121.40, 65.57),
                             pcbnew.FromMM(0.20))):
        board.Delete(item)
        sig1_removed += 1
if sig1_removed != 1:
    raise RuntimeError(f"expected one pickup-1 trunk, found {sig1_removed}")
add_via("CODEC_3V3_HP", (121.40, 65.57))
route("CODEC_3V3_HP",
      (121.40, 65.57, pcbnew.B_Cu),
      (114.00, 67.8718, pcbnew.B_Cu), 0.12, 0.30, 8.0)
route("SIG_CH1",
      (115.5545, 66.512, pcbnew.F_Cu),
      (130.0467, 61.0, pcbnew.B_Cu), 0.20, 0.32, 8.0)

# A bottom-layer I2C segment crosses directly beneath U3's MCLK pad.  Move it
# first so the MCLK via-in-pad is electrically and geometrically legal.
i2c_removed = 0
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != "CODEC3_I2C_SCL"
            or item.GetLayer() != pcbnew.B_Cu):
        continue
    points = (item.GetStart(), item.GetEnd())
    if all(120.0 <= pcbnew.ToMM(point.x) <= 130.0
           and 83.5 <= pcbnew.ToMM(point.y) <= 85.0
           for point in points):
        board.Delete(item)
        i2c_removed += 1
if i2c_removed != 3:
    raise RuntimeError(
        f"expected three local CODEC3_I2C_SCL tracks, found {i2c_removed}"
    )
add_via("MCLK_CODEC3", (121.35, 84.43))
route("CODEC3_I2C_SCL",
      (120.8768, 84.8596, pcbnew.B_Cu),
      (129.3453, 84.3566, pcbnew.B_Cu), 0.12, 0.22, 6.0)
route("MCLK_CODEC3",
      (121.35, 84.43, pcbnew.In2_Cu),
      (140.825, 55.00, pcbnew.F_Cu), 0.16, 0.24, 12.0)

# Move the bottom-side digital-codec rail out from directly under the two
# control-filter arrays.  This opens a proper fan-out channel for their signal
# pads and avoids adding blind/microvias to the cost build.
power_removed = 0
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != "CODEC_3V3_D"
            or item.GetLayer() != pcbnew.B_Cu):
        continue
    points = (item.GetStart(), item.GetEnd())
    if all(125.0 <= pcbnew.ToMM(point.x) <= 134.0
           and 85.0 <= pcbnew.ToMM(point.y) <= 88.0
           for point in points):
        board.Delete(item)
        power_removed += 1
if power_removed != 6:
    raise RuntimeError(
        f"expected six local CODEC_3V3_D tracks, found {power_removed}"
    )
route("CODEC_3V3_D",
      (133.719, 87.0069, pcbnew.B_Cu),
      (132.35, 85.50, pcbnew.B_Cu), 0.12, 0.30, 3.0)
route("CODEC_3V3_D",
      (132.35, 85.50, pcbnew.B_Cu),
      (125.7289, 87.7538, pcbnew.B_Cu), 0.12, 0.24, 5.0)

# Standard 0.40/0.20 mm controller fan-out vias fit the dense low-speed area
# while remaining within the cost fabricator's ordinary mechanical process.
local_router.VIA_DIAMETER = 0.40
local_router.VIA_DRILL = 0.20
local_router.VIA_CLEARANCE_MARGIN = 0.20

for net, start, goal in (
    ("CTRL_WIPER_03", (127.60, 87.80, pcbnew.B_Cu),
     (131.975, 96.8625, pcbnew.B_Cu)),
    ("CTRL_WIPER_05", (133.27, 87.80, pcbnew.B_Cu),
     (130.675, 96.8625, pcbnew.B_Cu)),
    ("CTRL_WIPER_05", (160.50, 73.62, pcbnew.In2_Cu),
     (133.27, 87.80, pcbnew.B_Cu)),
    ("CTRL_WIPER_08", (130.73, 87.80, pcbnew.B_Cu),
     (128.725, 97.3669, pcbnew.B_Cu)),
    ("CTRL_WIPER_07", (131.60, 87.80, pcbnew.B_Cu),
     (129.3473, 95.7544, pcbnew.In2_Cu)),
    ("CTRL_WIPER_12", (163.04, 81.24, pcbnew.In2_Cu),
     (142.9572, 86.8378, pcbnew.In2_Cu)),
):
    route(net, start, goal, 0.12, 0.18, 7.0)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Completed cost HAT local routes")
