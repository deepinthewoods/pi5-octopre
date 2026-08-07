#!/usr/bin/env python3
"""Remove an imported bulk route while retaining verified HAT preroutes."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"

board = pcbnew.LoadBoard(str(BOARD_PATH))
removed_tracks = 0
removed_zones = 0

# prepare_hat_4l_route.py locks every verified preroute before exporting the
# DSN.  The session importer deliberately leaves all new bulk routes unlocked,
# giving us a deterministic, non-destructive way to retry the autoroute.
for item in list(board.GetTracks()):
    if not item.IsLocked():
        board.Delete(item)
        removed_tracks += 1

# Keep placement/routing rule areas and remove only the four filled GND zones
# added by finish_hat_4l.py.
for zone in list(board.Zones()):
    if not zone.GetIsRuleArea():
        board.Delete(zone)
        removed_zones += 1

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(
    f"Restored HAT preroute: removed {removed_tracks} imported track/via items "
    f"and {removed_zones} copper zones; retained {len(board.GetTracks())} items"
)
