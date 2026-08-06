#!/usr/bin/env python3
"""Clear stale R3 ADC control-side copper after correcting its pin map."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"


def main():
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    nets = {"I2C_ROOT_SCL", "I2C_ROOT_SDA", "CONTROL_3V3"}
    x1, y1 = pcbnew.FromMM(149.0), pcbnew.FromMM(93.25)
    x2, y2 = pcbnew.FromMM(164.0), pcbnew.FromMM(97.65)
    remove = []
    for item in board.GetTracks():
        if item.GetNetname() not in nets:
            continue
        box = item.GetBoundingBox()
        if not (box.GetRight() < x1 or box.GetLeft() > x2
                or box.GetBottom() < y1 or box.GetTop() > y2):
            remove.append(item)
    for item in remove:
        board.Remove(item)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    print(f"Removed {len(remove)} stale ADC power/I2C track and via items")


if __name__ == "__main__":
    main()
