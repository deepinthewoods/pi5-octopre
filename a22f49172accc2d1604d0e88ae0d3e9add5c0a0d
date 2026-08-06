#!/usr/bin/env python3
"""Deterministically place the Pi-sized R2 AFE stacking board."""

from pathlib import Path
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "AFE" / "layout" / "layout.kicad_pcb"
board = pcbnew.LoadBoard(str(BOARD_PATH))
footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def place(ref, x, y, rotation=0, side="F"):
    fp = footprints.get(ref)
    if fp is None:
        raise RuntimeError(f"missing footprint {ref}")
    fp.SetPosition(mm(x, y))
    want_back = side == "B"
    if fp.IsFlipped() != want_back:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation)
    fp.Reference().SetLayer(pcbnew.B_Fab if want_back else pcbnew.F_Fab)
    fp.Reference().SetVisible(True)
    return fp


def add_text(text, x, y, size=0.8, rotation=0, layer=pcbnew.F_SilkS,
             justify=None):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(mm(x, y))
    item.SetLayer(layer)
    item.SetTextSize(mm(max(size, 0.8), max(size, 0.8)))
    item.SetTextThickness(pcbnew.FromMM(max(0.15, size * 0.15)))
    item.SetTextAngleDegrees(rotation)
    if layer == pcbnew.B_SilkS:
        item.SetMirrored(True)
    if justify == "left":
        item.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(item)


# R2 is a mechanical respin.  Run this after generating a fresh layout; the
# complete routed R1 board remains archived under manufacturing/release/R1.
if board.GetTracks():
    raise RuntimeError("place_afe.py requires a fresh unrouted generated layout")
for zone in list(board.Zones()):
    board.Remove(zone)
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS):
        board.Remove(drawing)

title = board.GetTitleBlock()
title.SetTitle("Pi-sized eight-channel high-impedance pickup AFE")
title.SetRevision("R2")
title.SetDate("2026-08-05")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 44.0))
board.GetDesignSettings().SetGridOrigin(mm(100.0, 44.0))

# Raspberry Pi 5 plan dimensions, aligned exactly over the Pi and HAT.  The
# right-hand 20 mm extends beyond the 65 mm HAT over the Pi USB/Ethernet end.
x0, y0, x1, y1 = 100.0, 44.0, 185.0, 100.0
for start, end in (
    ((x0, y0), (x1, y0)),
    ((x1, y0), (x1, y1)),
    ((x1, y1), (x0, y1)),
    ((x0, y1), (x0, y0)),
):
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
    edge.SetStart(mm(*start))
    edge.SetEnd(mm(*end))
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(pcbnew.FromMM(0.05))
    board.Add(edge)

# Assembly envelope from the user's dimensioned breakout drawing.  This is not
# board copper or an AFE cutout: it shows the fitted daughterboard spanning
# x=151..185 and y=72.19..100, with its RJ45 mouth flush at y=100.
for start, end in (
    ((151.0, 72.19), (185.0, 72.19)),
    ((185.0, 72.19), (185.0, 100.0)),
    ((185.0, 100.0), (151.0, 100.0)),
    ((151.0, 100.0), (151.0, 72.19)),
):
    envelope = pcbnew.PCB_SHAPE(board)
    envelope.SetShape(pcbnew.SHAPE_T_SEGMENT)
    envelope.SetStart(mm(*start))
    envelope.SetEnd(mm(*end))
    envelope.SetLayer(pcbnew.Dwgs_User)
    envelope.SetWidth(pcbnew.FromMM(0.15))
    board.Add(envelope)


def add_routing_keepout(name, layer, points):
    zone = pcbnew.ZONE(board)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in points:
        outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    zone.SetZoneName(name)
    zone.SetIsRuleArea(True)
    zone.SetLayer(layer)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    zone.SetDoNotAllowCopperPour(False)
    board.Add(zone)


# Freerouting otherwise packs the two longest op-amp feedback escapes too near
# the top outline.  This narrow rule strip preserves the 0.30 mm edge margin.
for layer, suffix in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
    add_routing_keepout(
        f"TOP_EDGE_ROUTE_KEEP_OUT_{suffix}", layer,
        ((100.0, 44.0), (185.0, 44.0), (185.0, 44.85), (100.0, 44.85)),
    )

# The four holes coincide with the Raspberry Pi/HAT M2.5 pattern so normal
# spacers can support the entire three-board stack.
place("H1", 103.5, 47.5)
place("H2", 161.5, 47.5)
place("H3", 103.5, 96.5)
place("H4", 161.5, 96.5)

# Eight identical vertical signal strips.  A deliberate gap between CH6 and
# CH7 contains the 2x10 stack connector without bending or crossing the header.
channel_x = (112.9, 119.8, 126.7, 133.6, 140.5, 147.4, 169.5, 178.0)
for channel, x in enumerate(channel_x, start=1):
    place(f"J{channel + 1}", x, 47.4)
    place(f"D{channel}", x - 2.0, 53.5, 90)
    r0 = 1 + (channel - 1) * 6
    c_in = 7 + (channel - 1) * 2
    c_out = c_in + 1
    place(f"R{r0 + 2}", x + 1.5, 54.8, 90)  # input protection
    place(f"C{c_in}", x, 58.5)               # 22 nF C0G coupling
    place(f"R{r0}", x, 62.0, 90)             # 1 M bias
    place(f"R{r0 + 1}", x, 65.5)             # follower feedback
    place(f"R{r0 + 4}", x, 71.0)             # output isolation
    if channel <= 6:
        place(f"C{c_out}", x, 76.0)          # polarized output coupling
        place(f"R{r0 + 5}", x, 80.5)         # output link
        place(f"R{r0 + 3}", x, 84.0, 90)     # optional discharge
    else:
        # Leave the measured breakout pin row clear at y=76.5 mm.
        place(f"C{c_out}", x, 81.0)
        place(f"R{r0 + 5}", x, 85.0)
        place(f"R{r0 + 3}", x, 90.5, 90)

# U1 sits in the far-left strip beside channels 1-4.  U2 occupies the clear
# lower-right pocket beside channels 7/8, avoiding five board-length feedback
# routes while retaining clearance to the stack header and mounting hole H4.
place("U1", 104.5, 63.5, 90)
place("U2", 162.5, 88.7, 90)
place("C5", 109.2, 63.5, 90)
place("C6", 166.7, 88.7, 90, "B")

# J1 is on the underside.  Pin 1 and every other pad line up exactly with the
# HAT's top-side male header at (157, 61), producing a straight-through stack.
place("J1", 153.0, 61.0, 180, "B")

# The measured 34.00 x 27.81 mm breakout is aligned with its RJ45 mouth at the
# bottom edge.  Pins 1-8 sit 4.3 mm from its rear edge, hence y=76.5 mm here.
# The ninth shield pin is absent.  Ground at both ends makes reversal benign.
place("J11", 159.2, 76.5, 90)

# Protected 9 V entry and the mid-rail reference occupy the bottom strip.
place("J10", 112.0, 96.0)
place("F1", 120.0, 96.0)
place("M1", 125.0, 96.0)
place("C1", 130.0, 96.0)
place("C2", 135.0, 96.0)
place("R49", 140.0, 95.5, 90)
place("R50", 144.0, 95.5, 90)
place("C3", 149.0, 96.0)
place("C4", 154.0, 96.0)

# Test pads form a compact row between the audio strips and power entry.
for index, ref in enumerate(("TP4", "TP5", "TP6", "TP7", "TP8", "TP9",
                             "TP10", "TP11")):
    place(ref, 120.0 + index * 4.0, 89.5)
place("TP1", 108.0, 89.5)  # 9 V
place("TP2", 112.0, 89.5)  # VREF
place("TP3", 116.0, 89.5)  # GND

# Assembly fiducials remain visible after either connector option is fitted.
place("FID1", 103.0, 54.5)
place("FID2", 181.5, 86.5)
place("FID3", 181.5, 70.0, side="B")

add_text("PI-HAT 8x2 AFE", 120.0, 45.4, 0.8,
         layer=pcbnew.B_SilkS, justify="left")
add_text("R2", 105.5, 91.0, 0.8)
for number, x in enumerate(channel_x, start=1):
    add_text(str(number), x, 45.2, 0.8)
add_text("AFE STACK", 157.5, 68.0, 0.8, 90, layer=pcbnew.Dwgs_User)
add_text("1 GND", 159.2, 79.7, 0.8, layer=pcbnew.Dwgs_User)
add_text("8 GND", 177.0, 79.7, 0.8, layer=pcbnew.Dwgs_User)
add_text("2-7 = CH1-CH6", 168.0, 98.8, 0.8)
add_text("RJ45 MOUTH AT BOARD EDGE", 168.0, 98.0, 0.8,
         layer=pcbnew.Dwgs_User)
add_text("PI-SIZED 85 x 56 mm", 106.0, 86.8, 0.8,
         layer=pcbnew.B_SilkS, justify="left")
add_text("R2  2026-08", 112.0, 88.3, 0.8,
         layer=pcbnew.B_SilkS, justify="left")

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(f"Placed {len(footprints)} footprints on a {x1-x0:.1f} x {y1-y0:.1f} mm outline")
