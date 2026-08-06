#!/usr/bin/env python3
"""Reserve the four ES8388 exposed-pad thermal-via arrays before routing."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")
existing = {
    (round(pcbnew.ToMM(t.GetPosition().x), 2),
     round(pcbnew.ToMM(t.GetPosition().y), 2))
    for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)
}

added = 0
for ref in ("U1", "U2", "U3", "U4"):
    pos = board.FindFootprintByReference(ref).GetPosition()
    cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
    for dx, dy in ((-0.55, -0.55), (0.55, -0.55),
                   (-0.55, 0.55), (0.55, 0.55)):
        key = (round(cx + dx, 2), round(cy + dy, 2))
        if key in existing:
            continue
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(*key))
        via.SetWidth(pcbnew.FromMM(0.45))
        via.SetDrill(pcbnew.FromMM(0.20))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(gnd)
        board.Add(via)
        existing.add(key)
        added += 1

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Reserved {added} new ES8388 thermal vias ({len(existing)} total vias)")
