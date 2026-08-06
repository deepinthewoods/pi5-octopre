#!/usr/bin/env python3
"""Reuse verified R1 routes for HAT nets whose complete pad geometry is unchanged."""

from collections import defaultdict
from pathlib import Path
import argparse

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
R1_PATH = ROOT / "manufacturing" / "release" / "R1" / "HAT" / "source" / "layout.kicad_pcb"
R2_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"


def pad_signatures(board):
    signatures = defaultdict(list)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            name = pad.GetNetname()
            if not name:
                continue
            pos = pad.GetPosition()
            size = pad.GetSize()
            copper_layers = tuple(
                layer for layer in range(32) if pad.GetLayerSet().Contains(layer)
            )
            signatures[name].append((
                pos.x, pos.y, size.x, size.y, copper_layers,
                int(pad.GetShape()),
            ))
    return {name: tuple(sorted(items)) for name, items in signatures.items()}


def clone_track(source, board, net):
    if isinstance(source, pcbnew.PCB_VIA):
        item = pcbnew.PCB_VIA(board)
        item.SetPosition(source.GetPosition())
        item.SetWidth(source.GetWidth(pcbnew.F_Cu))
        item.SetDrill(source.GetDrillValue())
        item.SetLayerPair(source.TopLayer(), source.BottomLayer())
    elif isinstance(source, pcbnew.PCB_ARC):
        item = pcbnew.PCB_ARC(board)
        item.SetStart(source.GetStart())
        item.SetMid(source.GetMid())
        item.SetEnd(source.GetEnd())
        item.SetWidth(source.GetWidth())
        item.SetLayer(source.GetLayer())
    else:
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(source.GetStart())
        item.SetEnd(source.GetEnd())
        item.SetWidth(source.GetWidth())
        item.SetLayer(source.GetLayer())
    item.SetNet(net)
    board.Add(item)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=R1_PATH)
    parser.add_argument("--input", type=Path, default=R2_PATH)
    parser.add_argument("--output", type=Path,
                        default=Path("/tmp/hat-r2-r1-route-transplant.kicad_pcb"))
    parser.add_argument(
        "--nets", nargs="*",
        help="copy only these named nets instead of every geometry-stable net",
    )
    parser.add_argument(
        "--stable-only", action="store_true",
        help="discard every existing R2 route before copying stable R1 nets",
    )
    args = parser.parse_args()

    r1 = pcbnew.LoadBoard(str(args.source))
    r2 = pcbnew.LoadBoard(str(args.input))
    r1_pads = pad_signatures(r1)
    r2_pads = pad_signatures(r2)
    stable = {
        name for name, signature in r2_pads.items()
        if name != "GND" and r1_pads.get(name) == signature
    }
    if args.nets:
        requested = set(args.nets)
        missing = requested - set(r2_pads) - set(r1_pads)
        if missing:
            raise RuntimeError(f"unknown requested nets: {sorted(missing)}")
        stable = requested
    r1_tracks = list(r1.GetTracks())

    removed = 0
    for item in list(r2.GetTracks()):
        if args.stable_only or item.GetNetname() in stable:
            r2.Delete(item)
            removed += 1

    copied = 0
    for item in r1_tracks:
        name = item.GetNetname()
        if name not in stable:
            continue
        clone_track(item, r2, r2.FindNet(name))
        copied += 1

    pcbnew.SaveBoard(str(args.output), r2)
    print(f"Stable nets: {len(stable)}; removed {removed} R2 and copied {copied} R1 track/via items")
    print("Stable net names:", ", ".join(sorted(stable)))
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
