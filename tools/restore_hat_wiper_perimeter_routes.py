#!/usr/bin/env python3
"""Recover selected proven wiper routes, retaining only clean improvements."""

import re
import shutil
import subprocess
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
BOARD_PATH = LAYOUT / "layout.kicad_pcb"
SOURCE_PATH = LAYOUT / "layout_pre_wiper_redesign.kicad_pcb"
PROJECT_PATH = LAYOUT / "layout.kicad_pro"
PROJECT_TEMPLATE = LAYOUT / "layout_pre_wiper_redesign.kicad_pro"
REPORT_PATH = LAYOUT / "drc_wiper_restore.rpt"
BACKUP_PATH = LAYOUT / ".wiper_restore_backup.kicad_pcb"

NETS = [
    "CTRL_WIPER_02", "CTRL_WIPER_03", "CTRL_WIPER_04",
    "CTRL_WIPER_05", "CTRL_WIPER_06", "CTRL_WIPER_12",
    "CTRL_WIPER_13", "CTRL_WIPER_14", "CTRL_WIPER_15",
    "CTRL_WIPER_16",
]


def drc():
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--severity-error",
         "--output", str(REPORT_PATH), str(BOARD_PATH)],
        check=True, capture_output=True, text=True,
    )
    text = REPORT_PATH.read_text()
    return (
        int(re.search(r"Found (\d+) DRC violations", text).group(1)),
        int(re.search(r"Found (\d+) unconnected pads", text).group(1)),
    )


def copy_net(source, board, net_name):
    source_net = source.FindNet(net_name)
    target_net = board.FindNet(net_name)
    added = 0
    for item in source.GetTracks():
        if item.GetNetCode() != source_net.GetNetCode():
            continue
        if isinstance(item, pcbnew.PCB_VIA):
            clone = pcbnew.PCB_VIA(board)
            clone.SetPosition(item.GetPosition())
            clone.SetWidth(item.GetWidth(pcbnew.F_Cu))
            clone.SetDrill(item.GetDrillValue())
            clone.SetLayerPair(item.TopLayer(), item.BottomLayer())
        else:
            clone = pcbnew.PCB_TRACK(board)
            clone.SetStart(item.GetStart())
            clone.SetEnd(item.GetEnd())
            clone.SetLayer(item.GetLayer())
            clone.SetWidth(item.GetWidth())
        clone.SetNet(target_net)
        clone.SetLocked(False)
        board.Add(clone)
        added += 1
    return added


source = pcbnew.LoadBoard(str(SOURCE_PATH))
violations, unconnected = drc()
if violations:
    raise RuntimeError(f"requires an error-clean board, found {violations}")

accepted = []
for net_name in NETS:
    shutil.copy2(BOARD_PATH, BACKUP_PATH)
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    added = copy_net(source, board, net_name)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)
    new_violations, new_unconnected = drc()
    if new_violations == 0 and new_unconnected < unconnected:
        print(
            f"Accepted {net_name}: +{added} items, "
            f"unconnected {unconnected} -> {new_unconnected}"
        )
        accepted.append(net_name)
        unconnected = new_unconnected
    else:
        print(
            f"Rejected {net_name}: +{added} items, violations "
            f"{new_violations}, unconnected {new_unconnected}"
        )
        shutil.copy2(BACKUP_PATH, BOARD_PATH)
        shutil.copy2(PROJECT_TEMPLATE, PROJECT_PATH)

BACKUP_PATH.unlink(missing_ok=True)
print(f"Accepted {len(accepted)} recovered wiper routes: {', '.join(accepted)}")
