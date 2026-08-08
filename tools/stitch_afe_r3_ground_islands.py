#!/usr/bin/env python3
"""Stitch every retained AFE ground-pour island to the opposite-layer plane."""

from pathlib import Path
import math
import sys
import pcbnew
import route_hat_remaining as router

ROOT = Path(__file__).resolve().parents[1]
BOARD_NAME = sys.argv[1] if len(sys.argv) > 1 else "AFE"
PATH = ROOT / "boards" / BOARD_NAME / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(PATH))
zones = {z.GetLayer(): z for z in board.Zones()
         if not z.GetIsRuleArea() and z.GetNetname() == "GND"}

# A stitching via must avoid every component pad and all non-ground copper.
obstacles = [p for f in board.GetFootprints() for p in f.Pads()
             if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD]
obstacles += [item for item in board.GetTracks() if item.GetNetname() != "GND"]


def outlines(zone):
    polys = zone.GetFilledPolysList(zone.GetLayer())
    return [polys.Outline(i) for i in range(polys.OutlineCount())]


def bbox_area(chain):
    box = chain.BBox()
    return box.GetWidth() * box.GetHeight()


def safe(point):
    return not any(item.HitTest(point, pcbnew.FromMM(0.48)) for item in obstacles)


added = []
bridges = []
for layer, zone in zones.items():
    other_layer = pcbnew.B_Cu if layer == pcbnew.F_Cu else pcbnew.F_Cu
    own = outlines(zone)
    other = outlines(zones[other_layer])
    own_main = max(own, key=bbox_area)
    other_main = max(other, key=bbox_area)
    for island in own:
        if island is own_main:
            continue
        # A GND through-hole already stitches this island through its plated
        # barrel; do not add a second drill beside it.
        if any(pad.GetNetname() == "GND"
               and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
               and island.PointInside(pad.GetPosition())
               for footprint in board.GetFootprints() for pad in footprint.Pads()):
            continue
        box = island.BBox()
        left, right = pcbnew.ToMM(box.GetLeft()), pcbnew.ToMM(box.GetRight())
        top, bottom = pcbnew.ToMM(box.GetTop()), pcbnew.ToMM(box.GetBottom())
        candidate = None
        # Scan from the island centre outward so stitching remains compact.
        xs = [left + 0.10 * i for i in range(1, int((right-left)/0.10))]
        ys = [top + 0.10 * i for i in range(1, int((bottom-top)/0.10))]
        cx, cy = (left + right) / 2, (top + bottom) / 2
        points = sorted(((x, y) for x in xs for y in ys),
                        key=lambda p: math.hypot(p[0]-cx, p[1]-cy))
        for x, y in points:
            p = pcbnew.VECTOR2I_MM(x, y)
            if (island.PointInside(p)
                    and any(opposite.PointInside(p) for opposite in other)
                    and safe(p)):
                candidate = (x, y)
                break
        if candidate is None:
            island_point = next(
                ((x, y) for x, y in points
                 if island.PointInside(pcbnew.VECTOR2I_MM(x, y))
                 and safe(pcbnew.VECTOR2I_MM(x, y))), None)
            if island_point is None:
                ground_pad = next(
                    (pad for footprint in board.GetFootprints()
                     for pad in footprint.Pads()
                     if pad.GetNetname() == "GND"
                     and island.PointInside(pad.GetPosition())),
                    None,
                )
                if ground_pad is not None:
                    position = ground_pad.GetPosition()
                    island_point = (
                        pcbnew.ToMM(position.x), pcbnew.ToMM(position.y)
                    )
            if island_point is None:
                raise RuntimeError(
                    f"no safe point inside {board.GetLayerName(layer)} GND island "
                    f"{left:.2f},{top:.2f}–{right:.2f},{bottom:.2f}")
            candidates = []
            for ix in range(int((left-12.0)/0.25), int((right+12.0)/0.25)+1):
                for iy in range(int((top-12.0)/0.25), int((bottom+12.0)/0.25)+1):
                    x, y = ix*0.25, iy*0.25
                    p = pcbnew.VECTOR2I_MM(x, y)
                    if own_main.PointInside(p) and safe(p):
                        candidates.append((math.dist(island_point, (x, y)), (x, y)))
            if not candidates:
                raise RuntimeError("no safe bridge target in main GND plane")
            bridges.append((layer, layer, island_point, min(candidates)[1]))
            continue
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(*candidate))
        via.SetWidth(pcbnew.FromMM(0.60))
        via.SetDrill(pcbnew.FromMM(0.30))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(board.FindNet("GND"))
        board.Add(via)
        obstacles.append(via)
        added.append((board.GetLayerName(layer), candidate))

for layer, other_layer, start, goal in bridges:
    router.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
    router.route(board, "GND", start + (layer,), goal + (other_layer,), pad=14.0, step=0.10)
    added.append((board.GetLayerName(layer) + " bridge", start))

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(PATH), board)
for layer, at in added:
    print(f"{BOARD_NAME}: stitched {layer} island at {at[0]:.2f}, {at[1]:.2f}")
