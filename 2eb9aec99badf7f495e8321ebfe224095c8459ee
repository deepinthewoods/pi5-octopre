#!/usr/bin/env python3
"""Add safe through-vias to disconnected filled GND-zone polygons."""

import argparse
from pathlib import Path

import pcbnew


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "board", nargs="?", type=Path,
        default=Path("boards/HAT/layout/layout.kicad_pcb"),
    )
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    gnd = board.FindNet("GND")
    for zone in board.Zones():
        if zone.GetZoneName() == "PI_HEADER_IN2_ESCAPE_KEEP_OUT":
            zone.SetDoNotAllowVias(False)
    existing_vias = [
        item for item in board.GetTracks()
        if isinstance(item, pcbnew.PCB_VIA)
    ]
    obstacles = [
        item for item in board.GetTracks()
        if item.GetNetCode() != gnd.GetNetCode()
    ] + [
        pad for footprint in board.GetFootprints() for pad in footprint.Pads()
        if pad.GetNetCode() not in (0, gnd.GetNetCode())
    ]
    added = 0
    unresolved = []

    for zone in board.Zones():
        if zone.GetZoneName() not in ("GND_TOP", "GND_BOTTOM"):
            continue
        polygons = zone.GetFilledPolysList(zone.GetLayer())
        outlines = [polygons.Outline(index) for index in range(polygons.OutlineCount())]
        if len(outlines) < 2:
            continue
        main_index = max(
            range(len(outlines)),
            key=lambda index: (
                outlines[index].BBox().GetWidth()
                * outlines[index].BBox().GetHeight()
            ),
        )
        for index, outline in enumerate(outlines):
            if index == main_index:
                continue
            if any(outline.PointInside(via.GetPosition()) for via in existing_vias
                   if via.GetNetCode() == gnd.GetNetCode()):
                continue
            box = outline.BBox()
            candidate = None
            for x in range(box.GetLeft() + pcbnew.FromMM(0.01),
                           box.GetRight(), pcbnew.FromMM(0.025)):
                for y in range(box.GetTop() + pcbnew.FromMM(0.01),
                               box.GetBottom(), pcbnew.FromMM(0.025)):
                    point = pcbnew.VECTOR2I(x, y)
                    if not outline.PointInside(point):
                        continue
                    if not all(outline.PointInside(pcbnew.VECTOR2I(x + dx, y + dy))
                               for dx, dy in (
                                   (pcbnew.FromMM(0.15), 0),
                                   (-pcbnew.FromMM(0.15), 0),
                                   (0, pcbnew.FromMM(0.15)),
                                   (0, -pcbnew.FromMM(0.15)),
                               )):
                        continue
                    if any(item.HitTest(point, pcbnew.FromMM(0.28))
                           for item in obstacles):
                        continue
                    if any(via.HitTest(point, pcbnew.FromMM(0.30))
                           for via in existing_vias):
                        continue
                    candidate = point
                    break
                if candidate is not None:
                    break
            if candidate is None:
                unresolved.append((zone.GetZoneName(), index))
                continue
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(candidate)
            via.SetWidth(pcbnew.FromMM(0.35))
            via.SetDrill(pcbnew.FromMM(0.15))
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            via.SetNet(gnd)
            board.Add(via)
            existing_vias.append(via)
            added += 1

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(args.board), board)
    print(f"Added {added} safe filled-island GND vias")
    if unresolved:
        print("Islands requiring a surface-track stitch:", unresolved)


if __name__ == "__main__":
    main()
