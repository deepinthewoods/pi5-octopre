#!/usr/bin/env python3
"""Reserve short B.Cu-to-F.Cu ground escapes before routing LONG_2L.

The two-layer board routes primarily on B.Cu over an F.Cu ground plane.  A
bottom-side ground pad therefore needs a local through via before signal
tracks occupy the escape channels.  This script adds ordinary 0.60/0.30 mm
dogbone vias (never via-in-pad) and refuses to save a partial result.
"""

from __future__ import annotations

from pathlib import Path
import math

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
VIA_DIAMETER = 0.60
VIA_DRILL = 0.30
TRACK_WIDTH = 0.20
# The generated placement board still carries KiCad's 0.16 mm default before
# routing net classes are applied.  Qualify against that stricter value so the
# reserved escapes remain legal in either state.
CLEARANCE = 0.16
EDGE_CLEARANCE = 0.30
BREAK_X = 185.0


def mm(point):
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


def point(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(footprint):
    return {str(field.GetName()): str(field.GetText())
            for field in footprint.GetFields()}


def distance_point_segment(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    length2 = vx * vx + vy * vy
    if length2 == 0:
        return math.dist(p, a)
    t = max(0.0, min(1.0,
                     ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / length2))
    return math.dist(p, (a[0] + t * vx, a[1] + t * vy))


board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(2)
gnd = board.FindNet("GND")
if gnd is None:
    raise RuntimeError("GND net is missing")
gnd_code = gnd.GetNetCode()

# This is a placement-stage operation.  Permit only the twenty sacrificial
# break bridges and make repeat execution an explicit error.
existing_vias = [track for track in board.GetTracks()
                 if isinstance(track, pcbnew.PCB_VIA)]
if existing_vias:
    raise RuntimeError("pre-route GND vias already exist; restore placement checkpoint")
existing_tracks = [track for track in board.GetTracks()
                   if not isinstance(track, pcbnew.PCB_VIA)]
if len(existing_tracks) != 20:
    raise RuntimeError(
        f"expected 20 break bridges at placement stage, found {len(existing_tracks)} tracks"
    )

all_pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads()]
drilled_pads = [pad for pad in all_pads if pad.HasDrilledHole()]
foreign_bottom_pads = [
    pad for pad in all_pads
    if pad.GetLayerSet().Contains(pcbnew.B_Cu) and pad.GetNetCode() != gnd_code
]


def inside_board(x, y):
    radius = VIA_DIAMETER / 2 + EDGE_CLEARANCE
    if not (100.0 + radius <= x <= 290.0 - radius
            and 100.0 + radius <= y <= 165.0 - radius):
        return False
    # Copper may approach either side of the score, but no dogbone may enter
    # the 1 mm copper-free separation corridor.
    return abs(x - BREAK_X) >= 0.5 + VIA_DIAMETER / 2


def via_clear(x, y, chosen):
    if not inside_board(x, y):
        return False
    p = point(x, y)
    via_radius = VIA_DIAMETER / 2 + CLEARANCE
    for pad in foreign_bottom_pads:
        if pad.HitTest(p, pcbnew.FromMM(via_radius)):
            return False
    # Even a same-net plated hole must meet drill-to-drill spacing.
    for pad in drilled_pads:
        px, py = mm(pad.GetPosition())
        drill_radius = max(pcbnew.ToMM(pad.GetDrillSizeX()),
                           pcbnew.ToMM(pad.GetDrillSizeY())) / 2
        if math.dist((x, y), (px, py)) < VIA_DRILL / 2 + drill_radius + 0.25:
            return False
    # Keep ordinary dogbone drills at least 0.30 mm edge-to-edge apart.
    for vx, vy in chosen:
        if math.dist((x, y), (vx, vy)) < VIA_DRILL + 0.30:
            return False
    return True


def segment_clear(start, end, own_pad):
    radius = TRACK_WIDTH / 2 + CLEARANCE
    length = math.dist(start, end)
    steps = max(1, math.ceil(length / 0.08))
    for index in range(1, steps + 1):
        t = index / steps
        p = point(start[0] + (end[0] - start[0]) * t,
                  start[1] + (end[1] - start[1]) * t)
        for pad in foreign_bottom_pads:
            if pad is own_pad:
                continue
            if pad.HitTest(p, pcbnew.FromMM(radius)):
                return False
    return True


targets = []
for footprint in board.GetFootprints():
    fp_pos = mm(footprint.GetPosition())
    path = fields(footprint).get("Path", footprint.GetReference())
    for pad in footprint.Pads():
        if (pad.GetNetCode() == gnd_code
                and pad.GetLayerSet().Contains(pcbnew.B_Cu)
                and not pad.HasDrilledHole()):
            px, py = mm(pad.GetPosition())
            # Edge pins and two-terminal bypass capacitors naturally escape
            # away from the package body.  Centre pads get cardinal choices.
            dx, dy = px - fp_pos[0], py - fp_pos[1]
            magnitude = math.hypot(dx, dy)
            if magnitude < 0.05:
                base_angle = -math.pi / 2
            else:
                base_angle = math.atan2(dy, dx)
            targets.append((path, footprint.GetReference(), pad, (px, py), base_angle))

# Route the most constrained codec IC pins first, then small IC pins, then
# roomy two-terminal bypass pads.  This prevents capacitors from consuming an
# escape site needed by a fine-pitch codec pin.
def priority(item):
    path, _reference, pad, _position, _angle = item
    codec_ic = path.startswith("CODEC") and ".U_CODEC" in path
    size = pcbnew.ToMM(pad.GetSizeX()) * pcbnew.ToMM(pad.GetSizeY())
    return (0 if codec_ic else 1, size, path, pad.GetNumber())


targets.sort(key=priority)
chosen = []
failures = []
routes = []
angle_offsets = (0, 18, -18, 36, -36, 55, -55, 75, -75, 90, -90, 120, -120, 180)
distances = (0.62, 0.78, 0.96, 1.18, 1.42, 1.70, 2.00, 2.35)

for path, reference, pad, start, base_angle in targets:
    selected = None
    for distance in distances:
        for offset in angle_offsets:
            angle = base_angle + math.radians(offset)
            end = (start[0] + distance * math.cos(angle),
                   start[1] + distance * math.sin(angle))
            if via_clear(*end, chosen) and segment_clear(start, end, pad):
                selected = end
                break
        if selected is not None:
            break
    if selected is None:
        failures.append(f"{reference}.{pad.GetNumber()} ({path})")
        continue
    chosen.append(selected)
    routes.append((pad, start, selected))

if failures:
    raise RuntimeError(
        "no legal ordinary-via ground escape for " + ", ".join(failures)
    )

for pad, start, end in routes:
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(point(*start))
    track.SetEnd(point(*end))
    track.SetLayer(pcbnew.B_Cu)
    track.SetWidth(pcbnew.FromMM(TRACK_WIDTH))
    track.SetNet(gnd)
    board.Add(track)

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(point(*end))
    via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
    via.SetDrill(pcbnew.FromMM(VIA_DRILL))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    board.Add(via)

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Reserved {len(routes)} local B.Cu GND dogbones with 0.60/0.30 mm vias")
