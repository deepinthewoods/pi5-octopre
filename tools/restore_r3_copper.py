#!/usr/bin/env python3
"""Restore retained R3 copper into an R4 board by matching net names."""

from pathlib import Path
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]


def clone_track(source, board, net):
    if isinstance(source, pcbnew.PCB_VIA):
        item = pcbnew.PCB_VIA(board)
        item.SetPosition(source.GetPosition())
        item.SetWidth(source.GetWidth(pcbnew.F_Cu))
        item.SetDrill(source.GetDrillValue())
        item.SetLayerPair(source.TopLayer(), source.BottomLayer())
    elif isinstance(source, pcbnew.PCB_ARC):
        item = pcbnew.PCB_ARC(board)
        item.SetStart(source.GetStart())
        item.SetMid(source.GetMid())
        item.SetEnd(source.GetEnd())
        item.SetWidth(source.GetWidth())
        item.SetLayer(source.GetLayer())
    else:
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(source.GetStart())
        item.SetEnd(source.GetEnd())
        item.SetWidth(source.GetWidth())
        item.SetLayer(source.GetLayer())
    item.SetNet(net)
    board.Add(item)


def restore(board_name):
    source_path = (ROOT / "manufacturing" / "release" / "R3" /
                   board_name / "source" / "layout.kicad_pcb")
    target_path = ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb"
    source = pcbnew.LoadBoard(str(source_path))
    target = pcbnew.LoadBoard(str(target_path))

    source_default = source.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    target_default = target.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    target_default.SetClearance(source_default.GetClearance())
    target_default.SetTrackWidth(source_default.GetTrackWidth())
    target_default.SetViaDiameter(source_default.GetViaDiameter())
    target_default.SetViaDrill(source_default.GetViaDrill())

    old = list(target.GetTracks())
    for item in old:
        target.Remove(item)

    copied = 0
    skipped = set()
    for item in source.GetTracks():
        name = item.GetNetname()
        net = target.FindNet(name)
        if net is None:
            skipped.add(name)
            continue
        clone_track(item, target, net)
        copied += 1

    pcbnew.ZONE_FILLER(target).Fill(target.Zones())
    pcbnew.SaveBoard(str(target_path), target)
    print(f"{board_name}: replaced {len(old)} items with {copied} retained R3 items")
    if skipped:
        print("Skipped obsolete nets:", ", ".join(sorted(skipped)))


if len(sys.argv) != 2 or sys.argv[1] not in {"HAT", "AFE"}:
    raise SystemExit("usage: restore_r3_copper.py HAT|AFE")
restore(sys.argv[1])
