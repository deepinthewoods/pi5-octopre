#!/usr/bin/env python3
"""Export one AFE net for rerouting around all other fixed copper."""

import argparse
from pathlib import Path

import pcbnew


parser = argparse.ArgumentParser()
parser.add_argument("--board", type=Path, required=True)
parser.add_argument("--dsn", type=Path, required=True)
parser.add_argument("--net", required=True)
args = parser.parse_args()

board = pcbnew.LoadBoard(str(args.board.resolve()))
target = board.FindNet(args.net)
if target is None or target.GetNetCode() == 0:
    raise RuntimeError(f"unknown net {args.net}")

for zone in list(board.Zones()):
    if not zone.GetIsRuleArea():
        board.Delete(zone)
for item in list(board.GetTracks()):
    if item.GetNetname() == args.net:
        board.Delete(item)
    else:
        item.SetLocked(True)

if not pcbnew.ExportSpecctraDSN(board, str(args.dsn.resolve())):
    raise RuntimeError("KiCad failed to export selective AFE DSN")
print(f"Exported {args.net} reroute DSN {args.dsn}")
