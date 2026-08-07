#!/usr/bin/env python3
"""Correct the deterministic fiducial and right-edge bulk-route issues."""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))


def point_key(point):
    return (point.x, point.y)


# Preserve the useful two-sided registration pair in a clear central channel.
for reference in ("FID1", "FID3"):
    board.FindFootprintByReference(reference).SetPosition(
        pcbnew.VECTOR2I_MM(150.0, 57.5)
    )

# The autorouter placed one PI_3V3 chain 0.177 mm from the right outline on
# In2.Cu, immediately beside other inner-layer routes.  Move just this chain to
# the back layer and pull its vertical node inward.  The lower endpoint already
# has a through via; add one ordinary transition at the upper endpoint.
segments = (
    ((150.8828, 51.7103), (164.7626, 65.5901)),
    ((164.7626, 65.5901), (164.7626, 91.4227)),
    ((164.7626, 91.4227), (163.7706, 92.4147)),
)
wanted = {
    frozenset((point_key(pcbnew.VECTOR2I_MM(*start)),
               point_key(pcbnew.VECTOR2I_MM(*end))))
    for start, end in segments
}
removed = set()
for item in list(board.GetTracks()):
    if (isinstance(item, pcbnew.PCB_VIA)
            or item.GetNetname() != "PI_3V3"
            or item.GetLayer() != pcbnew.In2_Cu):
        continue
    key = frozenset((point_key(item.GetStart()), point_key(item.GetEnd())))
    if key in wanted:
        board.Delete(item)
        removed.add(key)
if removed != wanted:
    raise RuntimeError(
        f"expected three PI_3V3 right-edge segments, removed {len(removed)}"
    )

via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I_MM(150.8828, 51.7103))
via.SetWidth(pcbnew.FromMM(0.60))
via.SetDrill(pcbnew.FromMM(0.30))
via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
via.SetNet(board.FindNet("PI_3V3"))
board.Add(via)

for start, end in (
    ((150.8828, 51.7103), (164.60, 65.5901)),
    ((164.60, 65.5901), (164.60, 91.4227)),
    ((164.60, 91.4227), (163.7706, 92.4147)),
):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(0.12))
    track.SetLayer(pcbnew.B_Cu)
    track.SetNet(board.FindNet("PI_3V3"))
    board.Add(track)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(BOARD_PATH), board)
print("Cleaned HAT fiducials and moved the right-edge PI rail to B.Cu")
