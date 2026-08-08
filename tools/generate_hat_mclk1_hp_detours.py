#!/usr/bin/env python3
"""Detour the codec HP rail around the selected standard MCLK1 via."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-via-candidates-v2" / "candidate-076.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "mclk-hp-detour-candidates"
OUTPUT.mkdir(exist_ok=True)


def point(item, which):
    p = item.GetStart() if which == "start" else item.GetEnd()
    return round(pcbnew.ToMM(p.x), 4), round(pcbnew.ToMM(p.y), 4)


def add_track(board, net, first, second):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(net)
    board.Add(track)


detours = []
for y in (68.45, 68.65, 68.85, 69.95, 70.15, 70.35):
    for left, right in ((117.85, 119.45), (117.65, 119.65),
                        (117.45, 119.85)):
        detours.append(((111.3449, 69.3301), (left, 69.3301),
                        (left, y), (right, y), (right, 69.3301),
                        (122.0801, 69.3301)))

for index, route in enumerate(detours, 1):
    board_path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, board_path)
    shutil.copy2(PROJECT, board_path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(board_path))
    removed = 0
    for item in list(board.GetTracks()):
        if (not isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == "CODEC_3V3_HP"
                and item.GetLayer() == pcbnew.B_Cu
                and {point(item, "start"), point(item, "end")}
                    == {(111.3449, 69.3301), (122.0801, 69.3301)}):
            board.Delete(item)
            removed += 1
    if removed != 1:
        raise RuntimeError(f"expected one HP trunk, removed {removed}")
    net = board.FindNet("CODEC_3V3_HP")
    for first, second in zip(route, route[1:]):
        add_track(board, net, first, second)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(board_path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(f"route={route}\n")
print(f"Wrote {len(detours)} HP detour candidates to {OUTPUT}")
