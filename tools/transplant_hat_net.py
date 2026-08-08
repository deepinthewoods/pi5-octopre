#!/usr/bin/env python3
"""Copy one net's routed copper from a HAT checkpoint into a candidate."""

from pathlib import Path
import argparse
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGET = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"

parser = argparse.ArgumentParser()
parser.add_argument("net")
parser.add_argument("source", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
args = parser.parse_args()

shutil.copy2(args.target, args.output)
source = pcbnew.LoadBoard(str(args.source))
target = pcbnew.LoadBoard(str(args.output))
target_net = target.FindNet(args.net)
if target_net is None:
    raise RuntimeError(f"target lacks net {args.net}")
for item in list(target.GetTracks()):
    if item.GetNetname() == args.net:
        target.Delete(item)
copied = 0
for item in source.GetTracks():
    if item.GetNetname() != args.net:
        continue
    duplicate = item.Duplicate()
    duplicate.SetNet(target_net)
    duplicate.SetLocked(False)
    target.Add(duplicate)
    copied += 1
pcbnew.SaveBoard(str(args.output), target)
print(f"Copied {copied} {args.net} items from {args.source} to {args.output}")
