#!/usr/bin/env python3
"""Remove the two codec-4 pin-order inversions before final routing.

The codec-4 ADCVREF/VMID pins and their local bypass capacitor pairs were in
opposite left/right order. The same was true of the codec-4 SCL/SDA pins and
their pull-ups. Swapping equal-package positions keeps every bypass part at
the codec while eliminating two unnecessary copper crossovers.
"""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
TARGET_NETS = {
    "CODEC4.CODEC4_ADCVREF",
    "CODEC4.CODEC4_VMID",
    "CODEC4_I2C_SCL",
    "CODEC4_I2C_SDA",
}


def swap_placement(board, first_ref, second_ref):
    first = board.FindFootprintByReference(first_ref)
    second = board.FindFootprintByReference(second_ref)
    if first is None or second is None:
        raise RuntimeError(f"missing footprint in swap: {first_ref}/{second_ref}")
    first_position = first.GetPosition()
    first_orientation = first.GetOrientation()
    first_side = first.GetLayer()
    first.SetPosition(second.GetPosition())
    first.SetOrientation(second.GetOrientation())
    if first.GetLayer() != second.GetLayer():
        first.Flip(first.GetPosition(), False)
    second.SetPosition(first_position)
    second.SetOrientation(first_orientation)
    if second.GetLayer() != first_side:
        second.Flip(second.GetPosition(), False)


board = pcbnew.LoadBoard(str(BOARD))
swap_placement(board, "C64", "C82")  # ADCVREF and VMID 10 uF, B.Cu
swap_placement(board, "C65", "C83")  # ADCVREF and VMID 100 nF, F.Cu
swap_placement(board, "R53", "R54")  # SCL and SDA pull-ups, F.Cu

removed = 0
for item in list(board.GetTracks()):
    if item.GetNetname() in TARGET_NETS:
        board.Delete(item)
        removed += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD), board)
print(f"Swapped codec-4 fan-out pairs and removed {removed} old route items")
