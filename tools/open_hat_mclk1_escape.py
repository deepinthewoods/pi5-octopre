#!/usr/bin/env python3
"""Open a legal codec-1 MCLK escape by locally reshaping two fan-out nets."""

from pathlib import Path
import argparse
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"


def mm(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


def close(a, b, tolerance=0.002):
    return abs(a[0] - b[0]) < tolerance and abs(a[1] - b[1]) < tolerance


def add_track(board, net, layer, start, end, width=0.12):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(net)
    board.Add(track)


def add_via(board, net, point):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*point))
    via.SetWidth(pcbnew.FromMM(0.50))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)


parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--source", type=Path, default=DEFAULT_BOARD)
args = parser.parse_args()
shutil.copy2(args.source, args.output)
board = pcbnew.LoadBoard(str(args.output))

# The original CODEC_3V3_D pad-2 escape crosses directly below MCLK pad 1.
# Replace only that short surface branch with a nearby via into its existing
# In1 trunk. The rest of the power tree remains unchanged.
d_remove_points = {
    (119.6, 69.43), (119.6, 69.9242), (119.2874, 69.9242),
    (118.025, 71.1866), (118.025, 71.9), (117.3077, 71.9),
    (117.1713, 71.7636),
}
removed_d = 0
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_TRACK)
            and not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "CODEC_3V3_D"
            and item.GetLayer() == pcbnew.F_Cu
            and close(mm(item.GetStart()), min(d_remove_points,
                                                key=lambda p: abs(p[0]-mm(item.GetStart())[0]) + abs(p[1]-mm(item.GetStart())[1])))
            and close(mm(item.GetEnd()), min(d_remove_points,
                                              key=lambda p: abs(p[0]-mm(item.GetEnd())[0]) + abs(p[1]-mm(item.GetEnd())[1])))):
        board.Delete(item)
        removed_d += 1
d_net = board.FindNet("CODEC_3V3_D")
d_via = (119.60, 70.50)
add_track(board, d_net, pcbnew.F_Cu, (119.60, 69.43), d_via)
add_via(board, d_net, d_via)
add_track(board, d_net, pcbnew.In1_Cu, d_via, (119.4474, 69.4875))

# Move the SCL layer transition left. Its replacement surface run is parallel
# to, rather than across, the new MCLK escape corridor.
s_remove_points = {
    (117.6093, 69.8107), (116.3714, 69.8107),
    (115.7119, 70.4702), (115.7119, 72.0989),
    (115.8223, 72.2093),
}
removed_scl = 0
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_TRACK)
            and not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "CODEC1_I2C_SCL"
            and item.GetLayer() == pcbnew.F_Cu
            and close(mm(item.GetStart()), min(s_remove_points,
                                                key=lambda p: abs(p[0]-mm(item.GetStart())[0]) + abs(p[1]-mm(item.GetStart())[1])))
            and close(mm(item.GetEnd()), min(s_remove_points,
                                              key=lambda p: abs(p[0]-mm(item.GetEnd())[0]) + abs(p[1]-mm(item.GetEnd())[1])))):
        board.Delete(item)
        removed_scl += 1
scl_net = board.FindNet("CODEC1_I2C_SCL")
scl_via = (112.80, 69.81)
add_track(board, scl_net, pcbnew.F_Cu, (117.6093, 69.8107), scl_via)
add_via(board, scl_net, scl_via)
add_track(board, scl_net, pcbnew.In1_Cu, scl_via, (115.8223, 72.2093))

# Add legal MCLK surface escapes at both endpoints. The inner-layer span is
# intentionally left to the selective router.
mclk = board.FindNet("MCLK_CODEC1")
source_via = (113.55, 70.15)
add_track(board, mclk, pcbnew.F_Cu, (119.15, 69.43), (119.15, 70.15))
add_track(board, mclk, pcbnew.F_Cu, (119.15, 70.15), source_via)
add_via(board, mclk, source_via)
goal_via = (140.825, 54.00)
add_track(board, mclk, pcbnew.F_Cu, (140.825, 52.50), goal_via)
add_via(board, mclk, goal_via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(args.output), board)
print(f"Removed {removed_d} CODEC_3V3_D and {removed_scl} SCL surface segments")
print(f"Wrote MCLK escape candidate {args.output}")
