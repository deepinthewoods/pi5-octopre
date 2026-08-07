#!/usr/bin/env python3
"""Stitch the seven narrow top GND pockets at their SMT pad exits."""

from pathlib import Path
import math
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
gnd = board.FindNet("GND")

# Remove the one first-pass microvia whose drill is too close to Pi mount H1.
for item in list(board.GetTracks()):
    if not isinstance(item, pcbnew.PCB_VIA) or item.GetNetCode() != gnd.GetNetCode():
        continue
    p = item.GetPosition()
    if abs(pcbnew.ToMM(p.x) - 142.1305) < 0.02 and abs(pcbnew.ToMM(p.y) - 151.3394) < 0.02:
        board.Delete(item)

zone = next(z for z in board.Zones() if z.GetZoneName() == "GND_TOP")
polys = zone.GetFilledPolysList(pcbnew.F_Cu)
islands = [polys.Outline(i) for i in range(polys.OutlineCount())]
main = max(islands, key=lambda chain: chain.BBox().GetWidth() * chain.BBox().GetHeight())

existing_vias = [item for item in board.GetTracks()
                 if isinstance(item, pcbnew.PCB_VIA)
                 and item.GetNetCode() == gnd.GetNetCode()]
pth = [pad for fp in board.GetFootprints() for pad in fp.Pads()
       if pad.GetNetname() == "GND" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
# These are precisely the islands that the via-only pass could not stitch.
unstitched = [island for island in islands if island is not main
              and not any(island.PointInside(v.GetPosition()) for v in existing_vias)
              and not any(island.PointInside(p.GetPosition()) for p in pth)]
for index, island in enumerate(unstitched, 1):
    island_items = [(fp, pad) for fp in board.GetFootprints() for pad in fp.Pads()
                    if pad.GetNetname() == "GND"
                    and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                    and island.PointInside(pad.GetPosition())]
    if not island_items:
        raise RuntimeError(f"no SMT GND pad found in top island {index}")
    fp, pad = island_items[0]
    centre = fp.GetPosition()
    point = pad.GetPosition()
    dx = pcbnew.ToMM(point.x - centre.x)
    dy = pcbnew.ToMM(point.y - centre.y)
    length = math.hypot(dx, dy)
    if length < 1e-6:
        raise RuntimeError(f"cannot infer outward pad direction for {fp.GetReference()}")
    # The via centre is 0.25 mm beyond the pad anchor, toward the exterior of
    # the package.  Its annulus still overlaps the pad, while its drill is
    # outside the component body and uses an ordinary through process.
    x = pcbnew.ToMM(point.x) + 0.25 * dx / length
    y = pcbnew.ToMM(point.y) + 0.25 * dy / length
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(x, y))
    via.SetWidth(pcbnew.FromMM(0.45))
    via.SetDrill(pcbnew.FromMM(0.20))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(gnd)
    board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Added {len(unstitched)} ordinary through-vias at SMT GND pad exits")
