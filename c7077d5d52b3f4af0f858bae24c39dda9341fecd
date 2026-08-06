#!/usr/bin/env python3
"""Remove one DRC pass of electrically redundant dangling tracks and vias."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import pcbnew


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", type=Path)
    args = parser.parse_args()

    with tempfile.NamedTemporaryFile(suffix=".json") as report:
        subprocess.run(
            ["kicad-cli", "pcb", "drc", "--format", "json",
             "--all-track-errors", "-o", report.name, str(args.board)],
            check=True, stdout=subprocess.DEVNULL,
        )
        data = json.load(report)

    dangling = {
        violation["items"][0]["uuid"]
        for violation in data["violations"]
        if violation["type"] in {"track_dangling", "via_dangling"}
    }
    board = pcbnew.LoadBoard(str(args.board))
    remove = [item for item in board.GetTracks()
              if item.m_Uuid.AsString() in dangling]
    for item in remove:
        board.Remove(item)
    pcbnew.SaveBoard(str(args.board), board)
    print(f"removed {len(remove)} dangling track/via items")


if __name__ == "__main__":
    main()
