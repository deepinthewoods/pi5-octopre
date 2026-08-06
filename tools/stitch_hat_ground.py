#!/usr/bin/env python3
"""Stitch safe SMD ground pads and front/back pours to the In1 plane."""

from pathlib import Path
import argparse
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD_PATH = ROOT / "boards" / "HAT" / "layout" / "layout.kicad_pcb"
parser = argparse.ArgumentParser()
parser.add_argument("board", nargs="?", type=Path, default=DEFAULT_BOARD_PATH)
args = parser.parse_args()
BOARD_PATH = args.board
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")


def add_ground_zone(layer, name):
    existing = next((z for z in board.Zones() if z.GetZoneName() == name), None)
    if existing is not None:
        existing.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        return
    zone = pcbnew.ZONE(board)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in ((100.20, 44.20), (164.80, 44.20),
                 (164.80, 99.80), (100.20, 99.80)):
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    zone.SetNet(gnd)
    zone.SetLayer(layer)
    zone.SetZoneName(name)
    zone.SetLocalClearance(pcbnew.FromMM(0.10))
    zone.SetMinThickness(pcbnew.FromMM(0.15))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(zone)


add_ground_zone(pcbnew.F_Cu, "GND_TOP")
add_ground_zone(pcbnew.In1_Cu, "GND_PLANE_IN1")
add_ground_zone(pcbnew.B_Cu, "GND_BOTTOM")

all_pads = [pad for fp in board.GetFootprints() for pad in fp.Pads()]
existing_vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
non_ground_tracks = [t for t in board.GetTracks()
                     if t.GetNetCode() not in (0, gnd.GetNetCode())]
clearance = pcbnew.FromMM(0.39)
added = 0
skipped = 0

for pad in all_pads:
    if pad.GetNetCode() != gnd.GetNetCode() or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
        continue
    size = pad.GetSize()
    if min(pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)) < 0.70:
        skipped += 1
        continue
    pos = pad.GetPosition()
    if any(via.HitTest(pos, pcbnew.FromMM(0.10)) for via in existing_vias):
        continue
    if any(track.HitTest(pos, clearance) for track in non_ground_tracks):
        skipped += 1
        continue
    if any(other is not pad and other.GetNetCode() not in (0, gnd.GetNetCode())
           and other.HitTest(pos, clearance) for other in all_pads):
        skipped += 1
        continue

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pos)
    via.SetWidth(pcbnew.FromMM(0.45))
    via.SetDrill(pcbnew.FromMM(0.20))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    board.Add(via)
    existing_vias.append(via)
    added += 1

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added {added} safe GND stitching vias; skipped {skipped} crowded SMD pads")
