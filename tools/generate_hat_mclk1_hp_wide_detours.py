#!/usr/bin/env python3
"""Generate wide B.Cu HP detours that clear the codec-1 RIN2 trunk end."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-via-candidates-v2" / "candidate-076.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "mclk-hp-wide-detour-candidates"
OUTPUT.mkdir(exist_ok=True)


def xy(point):
    return round(pcbnew.ToMM(point.x), 4), round(pcbnew.ToMM(point.y), 4)


def add_track(board, net, first, second):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(pcbnew.B_Cu)
    item.SetNet(net)
    board.Add(item)


routes = []
for y in [66.5 + 0.1 * value for value in range(16)]:
    for right in [128.8 + 0.2 * value for value in range(22)]:
        routes.append(((111.3449, 69.3301), (110.95, 68.9352),
                       (110.95, y), (right, y),
                       (right, 69.7), (122.0801, 69.3301)))

for index, route in enumerate(routes, 1):
    path = OUTPUT / f"candidate-{index:03d}.kicad_pcb"
    shutil.copy2(SOURCE, path)
    shutil.copy2(PROJECT, path.with_suffix(".kicad_pro"))
    board = pcbnew.LoadBoard(str(path))
    for item in list(board.GetTracks()):
        if (not isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == "CODEC_3V3_HP"
                and item.GetLayer() == pcbnew.B_Cu
                and {xy(item.GetStart()), xy(item.GetEnd())}
                    == {(111.3449, 69.3301), (122.0801, 69.3301)}):
            board.Delete(item)
            break
    else:
        raise RuntimeError("HP trunk not found")
    net = board.FindNet("CODEC_3V3_HP")
    for first, second in zip(route, route[1:]):
        add_track(board, net, first, second)
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(f"route={route}\n")
print(f"Wrote {len(routes)} wide HP detour candidates to {OUTPUT}")
