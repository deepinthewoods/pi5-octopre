#!/usr/bin/env python3
"""Apply HAT routing classes and export a Specctra DSN for Freerouting."""

from pathlib import Path
import math
import re
import sys
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = Path(next(
    (argument.split("=", 1)[1] for argument in sys.argv[1:]
     if argument.startswith("--board=")),
    ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb",
)).resolve()
DSN_PATH = Path(next(
    (argument.split("=", 1)[1] for argument in sys.argv[1:]
     if argument.startswith("--dsn=")),
    ROOT / "boards" / "HAT_4L" / "layout" / "hat_4l_unrouted.dsn",
)).resolve()
REFINE = "--refine" in sys.argv[1:]
SIGNAL_FIRST = "--signal-first" in sys.argv[1:]
EXCLUDE_CONTROLS = "--exclude-controls" in sys.argv[1:]
ONLY_CONTROLS = "--only-controls" in sys.argv[1:]
DENSE = "--dense" in sys.argv[1:]
ALL_SIGNAL_LAYERS = "--all-signal-layers" in sys.argv[1:]
NATIVE_FIXED = "--native-fixed" in sys.argv[1:]
ONLY_NET = next(
    (argument.split("=", 1)[1] for argument in sys.argv[1:]
     if argument.startswith("--only-net=")),
    None,
)
ONLY_NETS = next(
    (set(filter(None, argument.split("=", 1)[1].split(",")))
     for argument in sys.argv[1:] if argument.startswith("--only-nets=")),
    None,
)
if ONLY_NET is not None and ONLY_NETS is not None:
    raise RuntimeError("use either --only-net or --only-nets, not both")
TARGET_NETS = ({ONLY_NET} if ONLY_NET is not None else ONLY_NETS)
RIP_TARGETS = "--rip-targets" in sys.argv[1:]
if RIP_TARGETS and TARGET_NETS is None:
    raise RuntimeError("--rip-targets requires --only-net or --only-nets")
board = pcbnew.LoadBoard(str(BOARD_PATH))
board.SetCopperLayerCount(4)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(
    pcbnew.FromMM(0.10)
)
board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetTrackWidth(
    pcbnew.FromMM(0.12)
)

# Everything present at DSN export is a verified reserved path.  Mark it fixed
# so Freerouting routes the remaining ratsnest around it instead of recursively
# normalizing or moving the fine-pitch controller fan-out.
if not REFINE:
    for item in board.GetTracks():
        item.SetLocked(True)


def add_class(name, width, clearance=0.10, via=0.6, drill=0.3):
    netclass = pcbnew.NETCLASS(name)
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(width))
    netclass.SetViaDiameter(pcbnew.FromMM(via))
    netclass.SetViaDrill(pcbnew.FromMM(drill))
    board.GetNetClasses()[name] = netclass


if DENSE:
    # Residual cleanup profile: these dimensions remain inside JLCPCB's
    # ordinary four-layer capability while allowing legal neck-downs through
    # the 0.45/0.50 mm-pitch codec and controller fan-outs. Existing wider
    # copper is exported fixed and is therefore not narrowed.
    add_class("Power", 0.20, via=0.5, drill=0.3)
    add_class("Analog", 0.12, via=0.5, drill=0.3)
    add_class("DigitalClock", 0.12, via=0.5, drill=0.3)
    add_class("GroundPlane", 0.20, via=0.5, drill=0.3)
else:
    add_class("Power", 0.30, via=0.7, drill=0.35)
    add_class("Analog", 0.20)
    add_class("DigitalClock", 0.16)
    add_class("GroundPlane", 0.30, via=0.7, drill=0.35)

settings = board.GetDesignSettings().m_NetSettings
power_nets = {
    "GND", "PI_5V", "PI_5V_FUSED", "PI_3V3",
    "CODEC_3V3_A", "CODEC_3V3_HP", "CODEC_3V3_D", "CONTROL_3V3",
}
clock_nets = {
    "MCLK_12M288_RAW", "MCLK_CODEC1", "MCLK_CODEC2", "MCLK_CODEC3",
    "MCLK_CODEC4", "BCLK_CODEC1_SOURCE", "BCLK", "LRCK_CODEC1_SOURCE",
    "LRCK", "ADC_SD0_CODEC", "ADC_SD1_CODEC", "ADC_SD2_CODEC",
    "ADC_SD3_CODEC", "ADC_SD0", "ADC_SD1", "ADC_SD2", "ADC_SD3",
    "DAC_SD_PI", "DAC_SD_CODEC1",
}
for net in board.GetNetsByNetcode().values():
    name = net.GetNetname()
    if name == "GND":
        settings.SetNetclassPatternAssignment(name, "GroundPlane")
    elif name in power_nets:
        settings.SetNetclassPatternAssignment(name, "Power")
    elif name in clock_nets:
        settings.SetNetclassPatternAssignment(name, "DigitalClock")
    elif (name.startswith(("SIG_CH", "ALT_CH"))
          or "LIN1" in name or "RIN1" in name
          or "LIN2" in name or "RIN2" in name
          or "LOUT" in name or "ROUT" in name or name.startswith("HP_")
          or name.startswith("HEADPHONE_") or name.startswith("LINE_")):
        settings.SetNetclassPatternAssignment(name, "Analog")

if not REFINE:
    pcbnew.SaveBoard(str(BOARD_PATH), board)
# Freerouting recursively normalizes the legal branched geometry of the fixed
# controller fan-out.  Omit those completed nets only from the temporary router
# model; the checked KiCad board retains them, and the session importer is
# invoked with every CTRL_WIPER net in its preserve list.
dsn_board = pcbnew.LoadBoard(str(BOARD_PATH))
if ALL_SIGNAL_LAYERS:
    # Residual cleanup escape hatch: allow the router to use short, sparse
    # tracks on In1. The finished board still carries a filled GND zone on
    # that layer, which pours around accepted traces and is stitched to the
    # other ground layers. This is preferable to long surface detours on the
    # densely packed codec bank.
    dsn_board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_SIGNAL)
ROUTER_LAYERS = ((pcbnew.F_Cu, pcbnew.In1_Cu,
                  pcbnew.In2_Cu, pcbnew.B_Cu)
                 if ALL_SIGNAL_LAYERS else
                 (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu))
protected_nets = {
    f"CTRL_WIPER_{index:02d}" for index in range(1, 17)
    if any(item.GetNetname() == f"CTRL_WIPER_{index:02d}"
           for item in dsn_board.GetTracks())
}
if EXCLUDE_CONTROLS:
    protected_nets.update(
        f"CTRL_WIPER_{index:02d}" for index in range(1, 17)
    )
if ONLY_CONTROLS:
    control_nets = {f"CTRL_WIPER_{index:02d}" for index in range(1, 17)}
    protected_nets = {
        net.GetNetname() for net in board.GetNetsByNetcode().values()
        if net.GetNetCode() != 0 and net.GetNetname() not in control_nets
    }
if TARGET_NETS is not None:
    unknown = sorted(name for name in TARGET_NETS
                     if board.FindNet(name).GetNetCode() == 0)
    if unknown:
        raise RuntimeError(f"unknown target nets: {', '.join(unknown)}")
    protected_nets = {
        net.GetNetname() for net in board.GetNetsByNetcode().values()
        if net.GetNetCode() != 0 and net.GetNetname() not in TARGET_NETS
    }
if SIGNAL_FIRST:
    # Freerouting 2.2.x can recursively normalize the existing branched
    # control-power tree.  Keep it fixed/omitted while the wiper-free central
    # channels are used for the remaining audio, clock and I2C nets.
    protected_nets.update({"CONTROL_3V3", "GND"})

if TARGET_NETS is not None:
    # Selected nets may contain legal but topologically dead-ended partial
    # routes from an earlier bulk pass. Give Freerouting permission to reshape
    # only that copper; all other nets become immutable keepouts.
    for item in dsn_board.GetTracks():
        if item.GetNetname() in TARGET_NETS:
            item.SetLocked(False)

# For true selective rerouting, omit the selected nets' old, possibly
# dead-ended copper from the temporary model. Their pads remain in the DSN and
# Freerouting reconstructs the complete nets around every preserved route.
# The checked KiCad source board is untouched; a candidate importer deletes
# these nets only after a replacement session has been produced.
if RIP_TARGETS:
    for item in list(dsn_board.GetTracks()):
        if item.GetNetname() in TARGET_NETS:
            dsn_board.Delete(item)
if NATIVE_FIXED:
    # Keep completed copper as native locked Specctra wires instead of
    # replacing it with conservative polygon obstacles. This is useful for
    # very small local repairs where the expanded keepouts can close an
    # otherwise legal neck-down corridor.
    protected_nets = set()
refine_fixed_nets = protected_nets | {
    "LRCK_CODEC1_SOURCE",
    "CODEC1_ROUT2",
}
if REFINE:
    # Give Freerouting freedom to reorganize only its existing bulk solution.
    # The controller fan-out and the two most sensitive codec-source routes
    # remain immutable.
    for item in dsn_board.GetTracks():
        item.SetLocked(item.GetNetname() in refine_fixed_nets)

# Filled copper zones belong to the finished KiCad board, not the temporary
# pathfinding model.  Removing them here keeps incremental refinement focused
# on tracks, pads, vias, and rule areas; the source board retains all pours.
for zone in list(dsn_board.Zones()):
    if not zone.GetIsRuleArea():
        dsn_board.Delete(zone)


def add_keepout(layer, points, name):
    zone = pcbnew.ZONE(dsn_board)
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
    dsn_board.Add(zone)


def polygon_set(points):
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in points:
        chain.Append(pcbnew.VECTOR2I_MM(x, y))
    chain.SetClosed(True)
    result = pcbnew.SHAPE_POLY_SET()
    result.AddOutline(chain)
    return result


keepout_shapes = {
    layer: pcbnew.SHAPE_POLY_SET() for layer in ROUTER_LAYERS
}


def merge_keepout(layer, points):
    keepout_shapes[layer].BooleanAdd(polygon_set(points))


keepout_index = 0
for item in list(dsn_board.GetTracks()):
    if item.GetNetname() not in protected_nets:
        continue
    keepout_index += 1
    if isinstance(item, pcbnew.PCB_VIA):
        point = item.GetPosition()
        x, y = pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)
        radius = pcbnew.ToMM(item.GetWidth()) / 2 + 0.12
        polygon = ((x - radius, y - radius), (x + radius, y - radius),
                   (x + radius, y + radius), (x - radius, y + radius))
        for layer in ROUTER_LAYERS:
            merge_keepout(layer, polygon)
    else:
        start = item.GetStart()
        end = item.GetEnd()
        x0, y0 = pcbnew.ToMM(start.x), pcbnew.ToMM(start.y)
        x1, y1 = pcbnew.ToMM(end.x), pcbnew.ToMM(end.y)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length > 1e-6:
            radius = pcbnew.ToMM(item.GetWidth()) / 2 + 0.12
            ux, uy = dx / length, dy / length
            px, py = -uy * radius, ux * radius
            polygon = (
                (x0 - ux * radius + px, y0 - uy * radius + py),
                (x1 + ux * radius + px, y1 + uy * radius + py),
                (x1 + ux * radius - px, y1 + uy * radius - py),
                (x0 - ux * radius - px, y0 - uy * radius - py),
            )
            merge_keepout(item.GetLayer(), polygon)
    dsn_board.Delete(item)

# Overlapping per-segment obstacles provoke zero-length path bugs in
# Freerouting.  Merge them into a small set of clean, non-overlapping corridor
# polygons before exporting the temporary router model.
for layer, shapes in keepout_shapes.items():
    shapes.Simplify()
    for outline_index in range(shapes.OutlineCount()):
        chain = shapes.Outline(outline_index)
        points = []
        for point_index in range(chain.PointCount()):
            point = chain.CPoint(point_index)
            points.append((pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)))
        add_keepout(
            layer,
            points,
            f"WIPER_CORRIDOR_{layer}_{outline_index + 1}",
        )

# Specctra does not carry KiCad's 0.30 mm copper-to-edge constraint.  Reserve a
# 0.50 mm centre-line exclusion band along the lower outline so the bulk router
# cannot use the narrow strip that previously produced edge DRC failures.
lower_edge_band = (
    (100.0, 104.50), (165.0, 104.50),
    (165.0, 105.50), (100.0, 105.50),
)
for layer in ROUTER_LAYERS:
    add_keepout(layer, lower_edge_band, f"LOWER_EDGE_{layer}")

right_edge_band = (
    (164.50, 44.0), (165.50, 44.0),
    (165.50, 105.0), (164.50, 105.0),
)
for layer in ROUTER_LAYERS:
    add_keepout(layer, right_edge_band, f"RIGHT_EDGE_{layer}")

fiducial_band = (
    (149.10, 56.60), (150.90, 56.60),
    (150.90, 58.40), (149.10, 58.40),
)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    add_keepout(layer, fiducial_band, f"FIDUCIAL_PAIR_{layer}")
if not pcbnew.ExportSpecctraDSN(dsn_board, str(DSN_PATH)):
    raise RuntimeError("KiCad failed to export HAT DSN")

# Removing only the fixed wires leaves a ratsnest that the router tries to
# connect through its own keepout corridor.  Remove each protected net from the
# temporary Specctra network and rule membership as well, making these routes
# true immutable obstacles rather than routing work.  This edit affects only
# the generated DSN; the KiCad board remains the electrical source of truth.
dsn_text = DSN_PATH.read_text()
for net_name in sorted(protected_nets):
    pattern = rf"\n    \(net {re.escape(net_name)}\n      \(pins [^)]*\)\n    \)"
    dsn_text, count = re.subn(pattern, "", dsn_text)
    if count != 1:
        raise RuntimeError(f"expected one DSN network entry for {net_name}, found {count}")
    dsn_text = re.sub(rf"(?<!\S){re.escape(net_name)}(?!\S)", "", dsn_text)
DSN_PATH.write_text(dsn_text)

profile = "dense-cleanup" if DENSE else "standard"
print(f"Exported {DSN_PATH.relative_to(ROOT)} with four-layer Power/Analog/DigitalClock rules ({profile})")
