#!/usr/bin/env python3
"""Export a two-layer AFE DSN with completed signals fixed and GND open."""

import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--board", type=Path, required=True)
parser.add_argument("--dsn", type=Path, required=True)
args = parser.parse_args()

board = pcbnew.LoadBoard(str(args.board.resolve()))
if board is None:
    raise RuntimeError(f"failed to load {args.board}")
board.SetCopperLayerCount(2)

# Existing signal copper is the verified autorouter result.  It is exported as
# fixed geometry so the ground completion pass can only use the remaining
# space and cannot trade audio routes against the ground network.
for item in board.GetTracks():
    item.SetLocked(item.GetNetname() != "GND")

# Copper pours are refilled after importing the explicit GND paths.  They are
# omitted from the pathfinder model to avoid turning isolated pour fragments
# into artificial obstacles.
for zone in list(board.Zones()):
    if not zone.GetIsRuleArea():
        board.Delete(zone)

settings = board.GetDesignSettings().m_NetSettings
ground_class = pcbnew.NETCLASS("GroundRoute")
ground_class.SetClearance(pcbnew.FromMM(0.16))
ground_class.SetTrackWidth(pcbnew.FromMM(0.30))
ground_class.SetViaDiameter(pcbnew.FromMM(0.60))
ground_class.SetViaDrill(pcbnew.FromMM(0.30))
board.GetNetClasses()["GroundRoute"] = ground_class
settings.SetNetclassPatternAssignment("GND", "GroundRoute")

args.dsn.parent.mkdir(parents=True, exist_ok=True)
if not pcbnew.ExportSpecctraDSN(board, str(args.dsn.resolve())):
    raise RuntimeError("KiCad failed to export the AFE ground-routing DSN")
print(f"Exported ground completion DSN {args.dsn}")
