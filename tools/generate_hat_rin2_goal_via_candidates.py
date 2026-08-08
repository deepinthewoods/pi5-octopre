#!/usr/bin/env python3
"""Generate ordinary-via landing candidates for the CODEC1 RIN2 inner run."""

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "boards" / "HAT_4L" / "layout"
SOURCE = LAYOUT / "mclk-hp-full-detour-candidates" / "candidate-013.kicad_pcb"
OUTPUT = LAYOUT / "rin2-goal-via-candidates"
NET = "CODEC1.CODEC1_RIN2_FILTERED"
OUTPUT.mkdir(exist_ok=True)


def add_track(board, first, second):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*first))
    track.SetEnd(pcbnew.VECTOR2I_MM(*second))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(board.FindNet(NET))
    board.Add(track)


index = 0
for x_index in range(11):
    x = 126.8 + x_index * 0.2
    for y_index in range(11):
        y = 67.2 + y_index * 0.2
        index += 1
        path = OUTPUT / f"candidate-{index:04d}.kicad_pcb"
        shutil.copy2(SOURCE, path)
        shutil.copy2(LAYOUT / "layout.kicad_pro", path.with_suffix(".kicad_pro"))
        board = pcbnew.LoadBoard(str(path))
        for item in list(board.GetTracks()):
            if (not isinstance(item, pcbnew.PCB_VIA)
                    and item.GetNetname() == NET
                    and item.GetLayer() == pcbnew.B_Cu):
                board.Delete(item)
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(x, y))
        via.SetWidth(pcbnew.FromMM(0.50))
        via.SetDrill(pcbnew.FromMM(0.30))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(board.FindNet(NET))
        board.Add(via)
        add_track(board, (x, y), (128.525, 68.3))
        pcbnew.SaveBoard(str(path), board)
        (OUTPUT / f"candidate-{index:04d}.txt").write_text(
            f"landing=({x:.3f},{y:.3f})\n"
        )
print(f"Wrote {index} landing candidates to {OUTPUT.relative_to(ROOT)}")
