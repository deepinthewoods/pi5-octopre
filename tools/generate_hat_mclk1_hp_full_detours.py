#!/usr/bin/env python3
"""Generate full-span B.Cu HP rail detours around the MCLK1 via."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-via-candidates-v2" / "candidate-076.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "mclk-hp-full-detour-candidates"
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


ys = [64.0 + 0.25 * index for index in range(49)]
for index, y in enumerate(ys, 1):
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
    route = ((111.3449, 69.3301), (110.95, 68.9352),
             (110.95, y), (122.45, y),
             (122.45, 69.70), (122.0801, 69.3301))
    for first, second in zip(route, route[1:]):
        add_track(board, net, first, second)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(path), board)
    (OUTPUT / f"candidate-{index:03d}.txt").write_text(f"y={y} route={route}\n")
print(f"Wrote {len(ys)} HP full-detour candidates to {OUTPUT}")
