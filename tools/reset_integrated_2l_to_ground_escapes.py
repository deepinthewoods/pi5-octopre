#!/usr/bin/env python3
"""Remove imported integrated-board routes while retaining locked GND escapes."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"

board = pcbnew.LoadBoard(str(BOARD_PATH))
removed_tracks = 0
removed_zones = 0

for item in list(board.GetTracks()):
    if item.IsLocked() and item.GetNetname() == "GND":
        continue
    board.Delete(item)
    removed_tracks += 1

for zone in list(board.Zones()):
    if zone.GetIsRuleArea():
        continue
    board.Delete(zone)
    removed_zones += 1

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(
    f"Reset integrated route: removed {removed_tracks} track/via items and "
    f"{removed_zones} copper zones; retained {len(board.GetTracks())} "
    "locked GND escape items"
)
