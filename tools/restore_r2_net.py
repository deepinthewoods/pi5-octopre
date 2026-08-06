#!/usr/bin/env python3
"""Restore one named net's DRC-clean copper from the R2 release."""

from pathlib import Path
import sys
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
if len(sys.argv) != 3 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: restore_r2_net.py HAT|AFE NET_NAME")
board_name, net_name = sys.argv[1:]
source_path = (ROOT / "manufacturing" / "release" / "R2" / board_name /
               "source" / "layout.kicad_pcb")
target_path = ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb"
source = pcbnew.LoadBoard(str(source_path))

# Copy geometry into plain Python values before deleting target items; this
# avoids stale cross-board SWIG wrappers in KiCad 9.
geometry = []
for item in source.GetTracks():
    if item.GetNetname() != net_name:
        continue
    if isinstance(item, pcbnew.PCB_VIA):
        geometry.append(("via", item.GetPosition(), item.GetWidth(pcbnew.F_Cu),
                         item.GetDrillValue(), item.TopLayer(), item.BottomLayer()))
    else:
        geometry.append(("track", item.GetStart(), item.GetEnd(),
                         item.GetWidth(), item.GetLayer()))
del source

target = pcbnew.LoadBoard(str(target_path))
remove = [item for item in target.GetTracks() if item.GetNetname() == net_name]
for item in remove:
    target.Remove(item)
net = target.FindNet(net_name)
for values in geometry:
    if values[0] == "via":
        item = pcbnew.PCB_VIA(target)
        item.SetPosition(values[1])
        item.SetWidth(values[2])
        item.SetDrill(values[3])
        item.SetLayerPair(values[4], values[5])
    else:
        item = pcbnew.PCB_TRACK(target)
        item.SetStart(values[1])
        item.SetEnd(values[2])
        item.SetWidth(values[3])
        item.SetLayer(values[4])
    item.SetNet(net)
    target.Add(item)
pcbnew.SaveBoard(str(target_path), target)
print(f"{board_name}: restored {len(geometry)} R2 items for {net_name}")
