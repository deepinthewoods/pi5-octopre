#!/usr/bin/env python3
"""Jog the single Freerouting top-edge escape inside R2 edge clearance."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
net = board.FindNet("U2_IN7_P")


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def add_track(layer, start, end):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(point(*start))
    track.SetEnd(point(*end))
    track.SetLayer(layer)
    track.SetWidth(pcbnew.FromMM(0.16))
    track.SetNet(net)
    board.Add(track)


# Remove the three F.Cu pieces that Freerouting placed only 0.355 mm from the
# top edge.  A nearby U2_OUT7 escape leaves no room to shift them straight down,
# so the left end crosses on B.Cu and rejoins F.Cu beyond that escape.
tracks = list(board.GetTracks())
removed = 0
for item in tracks:
    if (not isinstance(item, pcbnew.PCB_VIA)
            and item.GetNetname() == "U2_IN7_P"
            and item.GetLayer() == pcbnew.F_Cu
            and max(item.GetStart().y, item.GetEnd().y) < pcbnew.FromMM(44.80)):
        board.Remove(item)
        removed += 1
if removed != 3:
    raise RuntimeError(f"expected 3 top-edge F.Cu tracks, removed {removed}")

# Relocate the two top-edge vias.  The left via moves beyond the crossing
# U2_OUT7 diagonal; the right via simply moves farther inboard.
edge_vias = sorted(
    (item for item in tracks
     if isinstance(item, pcbnew.PCB_VIA)
     and item.GetNetname() == "U2_IN7_P"
     and item.GetPosition().y < pcbnew.FromMM(44.80)),
    key=lambda via: via.GetPosition().x,
)
if len(edge_vias) != 2:
    raise RuntimeError(f"expected 2 top-edge vias, found {len(edge_vias)}")
edge_vias[0].SetPosition(point(109.50, 45.70))
edge_vias[1].SetPosition(point(174.1462, 45.70))

# Retarget the two B.Cu risers that terminated at the old via positions.
left_retargeted = right_retargeted = False
for item in tracks:
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != "U2_IN7_P"
            or item.GetLayer() != pcbnew.B_Cu):
        continue
    start, end = item.GetStart(), item.GetEnd()
    if min(start.y, end.y) >= pcbnew.FromMM(44.80):
        continue
    low_is_start = start.y < end.y
    low = start if low_is_start else end
    if low.x < pcbnew.FromMM(150.0):
        replacement = point(106.6461, 45.70)
        left_retargeted = True
    else:
        replacement = point(174.1462, 45.70)
        right_retargeted = True
    if low_is_start:
        item.SetStart(replacement)
    else:
        item.SetEnd(replacement)
if not (left_retargeted and right_retargeted):
    raise RuntimeError("failed to retarget both U2_IN7_P B.Cu risers")

add_track(pcbnew.B_Cu, (106.6461, 45.70), (109.50, 45.70))
add_track(pcbnew.F_Cu, (109.50, 45.70), (174.1462, 45.70))

pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Jogged U2_IN7_P inside the top edge with a B.Cu crossing")
