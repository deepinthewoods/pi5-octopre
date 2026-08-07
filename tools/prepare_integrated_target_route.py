#!/usr/bin/env python3
"""Export a refinement DSN with only selected nets allowed to move."""

from pathlib import Path
import re
import sys
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
DSN_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "integrated_2l_target.dsn"
targets = frozenset(sys.argv[1:])
if not targets:
    raise SystemExit("usage: prepare_integrated_target_route.py NET [NET ...]")

board = pcbnew.LoadBoard(str(BOARD_PATH))
for name in targets:
    if board.FindNet(name).GetNetCode() == 0:
        raise RuntimeError(f"unknown target net {name}")

for item in board.GetTracks():
    item.SetLocked(item.GetNetname() not in targets)
for zone in list(board.Zones()):
    board.Delete(zone)

if not pcbnew.ExportSpecctraDSN(board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export target-route DSN")

# GND is intentionally completed by the final pours, not this refinement.
text = DSN_PATH.read_text()
pattern = r"\n    \(net GND\n      \(pins [^)]*\)\n    \)"
text, count = re.subn(pattern, "", text)
if count != 1:
    raise RuntimeError(f"expected one DSN GND network entry, found {count}")
text = re.sub(r"(?<!\S)GND(?!\S)", "", text)
DSN_PATH.write_text(text)

print("Exported target refinement for " + ", ".join(sorted(targets)))
