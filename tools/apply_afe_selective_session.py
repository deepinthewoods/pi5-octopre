#!/usr/bin/env python3
"""Replace one AFE net with its tracks and vias from a Freerouting session."""

import argparse
from pathlib import Path

import pcbnew

from import_freerouting_session import main as import_session


parser = argparse.ArgumentParser()
parser.add_argument("--board", type=Path, required=True)
parser.add_argument("--session", type=Path, required=True)
parser.add_argument("--net", required=True)
args = parser.parse_args()

board_path = args.board.resolve()
board = pcbnew.LoadBoard(str(board_path))
for item in list(board.GetTracks()):
    if item.GetNetname() == args.net:
        board.Delete(item)
pcbnew.SaveBoard(str(board_path), board)

import_session(board_path, args.session.resolve(), only_nets=frozenset({args.net}))
print(f"Replaced {args.net} from {args.session}")
