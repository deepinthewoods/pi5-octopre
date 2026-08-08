#!/usr/bin/env python3
"""Generate inner-layer HP trunk replacements around the MCLK1 via."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-via-candidates-v2" / "candidate-076.kicad_pcb"
PROJECT = LAYOUT / "layout.kicad_pro"
OUTPUT = LAYOUT / "mclk-hp-inner-detour-candidates"
OUTPUT.mkdir(exist_ok=True)


def xy(point):
    return round(pcbnew.ToMM(point.x), 4), round(pcbnew.ToMM(point.y), 4)


def add_track(board, net, layer, first, second):
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*first))
    item.SetEnd(pcbnew.VECTOR2I_MM(*second))
    item.SetWidth(pcbnew.FromMM(0.12))
    item.SetLayer(layer)
    item.SetNet(net)
    board.Add(item)


def add_via(board, net, position):
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*position))
    item.SetWidth(pcbnew.FromMM(0.50))
    item.SetDrill(pcbnew.FromMM(0.30))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(net)
    board.Add(item)


index = 0
for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):
    for y in [62.0 + 0.25 * value for value in range(61)]:
        index += 1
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
        first = (111.3449, 69.3301)
        second = (122.0801, 69.3301)
        add_via(board, net, first)
        add_via(board, net, second)
        route = (first, (first[0], y), (second[0], y), second)
        for a, b in zip(route, route[1:]):
            add_track(board, net, layer, a, b)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(path), board)
        (OUTPUT / f"candidate-{index:03d}.txt").write_text(
            f"layer={board.GetLayerName(layer)} y={y} route={route}\n"
        )
print(f"Wrote {index} HP inner-detour candidates to {OUTPUT}")
