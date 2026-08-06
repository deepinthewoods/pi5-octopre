#!/usr/bin/env python3
"""Move C68 beside the codec-4 fanout so ADC and VREF do not cross."""

import argparse
from pathlib import Path

import pcbnew


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "board", nargs="?", type=Path,
        default=Path("boards/HAT/layout/layout.kicad_pcb"),
    )
    parser.add_argument("--x", type=float, default=142.8)
    parser.add_argument("--y", type=float, default=82.5)
    parser.add_argument("--rotation", type=float, default=90.0)
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board))
    footprint = board.FindFootprintByReference("C68")
    expected = pcbnew.VECTOR2I_MM(141.1, 82.5)
    if footprint.GetPosition() != expected:
        position = footprint.GetPosition()
        raise RuntimeError(
            f"expected C68 at (141.1, 82.5), found "
            f"({pcbnew.ToMM(position.x)}, {pcbnew.ToMM(position.y)})"
        )
    footprint.SetPosition(pcbnew.VECTOR2I_MM(args.x, args.y))
    footprint.SetOrientationDegrees(args.rotation)
    pcbnew.SaveBoard(str(args.board), board)
    print(
        f"Moved C68 to ({args.x}, {args.y}) at {args.rotation} degrees "
        "for separate ADC and VREF escapes"
    )


if __name__ == "__main__":
    main()
