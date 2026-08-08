#!/usr/bin/env python3
"""Replace four residual utility nets with their clean reserved routes."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
DEST = LAYOUT / "layout.kicad_pcb"
SOURCE = LAYOUT / "checkpoint_critical_reserved_v2_2026-08-08.kicad_pcb"
NETS = {
    "CODEC2.CODEC2_LIN2_FILTERED",
    "MCLK_CODEC3",
    "CODEC4_I2C_SDA",
    "PI_5V",
}

destination = pcbnew.LoadBoard(str(DEST))
source = pcbnew.LoadBoard(str(SOURCE))
for item in list(destination.GetTracks()):
    if item.GetNetname() in NETS:
        destination.Delete(item)

added = 0
for item in source.GetTracks():
    net_name = item.GetNetname()
    if net_name not in NETS:
        continue
    duplicate = item.Duplicate()
    duplicate.SetNet(destination.FindNet(net_name))
    duplicate.SetLocked(True)
    destination.Add(duplicate)
    added += 1

pcbnew.ZONE_FILLER(destination).Fill(destination.Zones())
pcbnew.SaveBoard(str(DEST), destination)
print(f"Transplanted {added} utility track/via items across {len(NETS)} nets")
