#!/usr/bin/env python3
"""Move one LOUT2 segment and reserve its former corridor for a GND via."""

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
    start = pcbnew.VECTOR2I_MM(139.7159, 86.9146)
    end = pcbnew.VECTOR2I_MM(136.4919, 90.1386)
    matches = [
        item for item in board.GetTracks()
        if not isinstance(item, pcbnew.PCB_VIA)
        and item.GetNetname() == "CODEC1_LOUT2"
        and item.GetLayer() == pcbnew.In2_Cu
        and item.GetStart() == start
        and item.GetEnd() == end
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one LOUT2 island-crossing segment, found {len(matches)}")
    board.Delete(matches[0])

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(138.5594, 88.0))
    via.SetWidth(pcbnew.FromMM(0.35))
    via.SetDrill(pcbnew.FromMM(0.15))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet("GND"))
    board.Add(via)

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(args.board), board)
    print("Removed the LOUT2 island-crossing segment and added its GND via")


if __name__ == "__main__":
    main()
