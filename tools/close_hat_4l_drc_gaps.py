#!/usr/bin/env python3
"""Close HAT DRC gaps one at a time, retaining only clean improvements."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pcbnew
import route_hat_remaining as local_router


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
REPORT_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "drc_gap_close.rpt"
BACKUP_PATH = ROOT / "boards" / "HAT_4L" / "layout" / ".gap_close_backup.kicad_pcb"

ITEM = re.compile(
    r"@\(([0-9.]+) mm, ([0-9.]+) mm\): .*?\[([^]]+)\].*?"
    r"(?: on (F\.Cu|In2\.Cu|B\.Cu))?(?:,|$)"
)

local_router.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
local_router.VIA_DIAMETER = 0.35
local_router.VIA_DRILL = 0.15
local_router.VIA_CLEARANCE_MARGIN = 0.28

# Preserve almost all of the grid router's generous clearance envelope when
# reducing staircases to ordinary track segments.
def conservative_simplify(points, tolerance=0.005):
    result = [points[0]]
    for point in points[1:]:
        if len(result) > 1:
            a, b = result[-2], result[-1]
            cross = ((b[0] - a[0]) * (point[1] - b[1])
                     - (b[1] - a[1]) * (point[0] - b[0]))
            if abs(cross) < 1e-9:
                result[-1] = point
                continue
        result.append(point)
    return result


local_router.simplify = conservative_simplify


def run_drc():
    result = subprocess.run(
        ["kicad-cli", "pcb", "drc", "--severity-error",
         "--output", str(REPORT_PATH),
         str(BOARD_PATH)],
        check=True,
        text=True,
        capture_output=True,
    )
    text = REPORT_PATH.read_text()
    violations = int(re.search(r"Found (\d+) DRC violations", text).group(1))
    unconnected = int(re.search(r"Found (\d+) unconnected pads", text).group(1))
    return violations, unconnected, result.stdout.strip()


def parse_gaps():
    lines = REPORT_PATH.read_text().splitlines()
    gaps = []
    for index, line in enumerate(lines):
        if not line.startswith("[unconnected_items]"):
            continue
        block = lines[index + 1:index + 5]
        if any("Zone 'GND_" in entry for entry in block):
            continue
        endpoints = []
        for entry in block:
            match = ITEM.search(entry)
            if not match:
                continue
            x, y, net_name, layer_name = match.groups()
            endpoints.append((float(x), float(y), net_name, layer_name))
        if len(endpoints) == 2 and endpoints[0][2] == endpoints[1][2]:
            gaps.append(endpoints)
    return gaps


def layer_id(name, other_name):
    if name == "F.Cu":
        return pcbnew.F_Cu
    if name == "In2.Cu":
        return pcbnew.In2_Cu
    if name == "B.Cu":
        return pcbnew.B_Cu
    # A plated through-hole endpoint is available on every layer. Prefer the
    # other endpoint's layer to avoid an unnecessary transition.
    return layer_id(other_name, "F.Cu") if other_name else pcbnew.F_Cu


def width_for(net_name):
    # These are short final escapes through fine-pitch codec/controller areas.
    # Use a legal 0.12 mm neck-down; the existing trunks retain their wider
    # power, analog, and clock widths.
    return 0.12


violations, unconnected, _ = run_drc()
if violations:
    raise RuntimeError(f"gap closer requires a clean starting board, found {violations}")

failed = set()
accepted = 0
attempts = 0
attempt_limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
only_nets = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
while True:
    gaps = parse_gaps()
    candidate = next(
        (gap for gap in gaps
         if tuple(tuple(item) for item in gap) not in failed
         and (only_nets is None or gap[0][2] in only_nets)),
        None,
    )
    if candidate is None:
        break

    signature = tuple(tuple(item) for item in candidate)
    attempts += 1
    first, second = candidate
    net_name = first[2]
    if net_name == "CODEC_3V3_D":
        if (round(first[0], 4), round(first[1], 4),
                round(second[0], 4), round(second[1], 4)) == (
                    118.6987, 71.2263, 119.6000, 69.4300):
            first = (118.6987, 69.9916, net_name, "In2.Cu")
            second = (119.6000, 69.4300, net_name, "In2.Cu")
        elif (round(first[0], 4), round(first[1], 4)) == (119.6000, 69.4300):
            first = (118.6987, 69.9916, net_name, "In2.Cu")
    if (net_name == "CODEC_3V3_A"
            and {round(first[0], 4), round(second[0], 4)} == {118.9624, 111.0000}):
        first = (112.4000, 69.9000, net_name, "In2.Cu")
        second = (120.8531, 71.0092, net_name, "In2.Cu")
    alternate_starts = {
        # The DRC names the U1 pad as this connected component's
        # representative. Start at its exposed In2 endpoint instead, beyond
        # the newly installed digital-power via.
        ("MCLK_CODEC1", 119.1500, 69.4300):
            (118.4500, 69.3000, "MCLK_CODEC1", "In2.Cu"),
        ("CODEC_3V3_A", 111.0000, 71.3250):
            (112.4000, 69.9000, "CODEC_3V3_A", "In2.Cu"),
        # C90 pad 7 is already tied to this exposed transition via. Starting
        # there avoids dropping another via beside the adjacent WIPER_08
        # inner-layer escape.
        ("CTRL_WIPER_06", 132.4000, 87.8000):
            (131.6500, 88.5500, "CTRL_WIPER_06", "In2.Cu"),
        # Join WIPER_12 on the exposed middle of its existing B.Cu diagonal,
        # at its south-edge controller pad, rather than at the tightly packed
        # middle of the controller fanout.
        ("CTRL_WIPER_12", 137.0300, 94.0000):
            (138.3250, 96.8625, "CTRL_WIPER_12", "B.Cu"),
    }
    first = alternate_starts.get(
        (net_name, round(first[0], 4), round(first[1], 4)),
        first,
    )
    if (net_name == "CTRL_WIPER_06"
            and (round(second[0], 4), round(second[1], 4))
            == (132.4000, 87.8000)):
        second = (131.6500, 88.5500, net_name, "In2.Cu")
    alternate_targets = {
        ("CODEC_3V3_A", 122.2500, 84.4300):
            (123.1255, 86.9000, "CODEC_3V3_A", "F.Cu"),
        ("MCLK_CODEC1", 118.4500, 69.3000):
            (123.0000, 59.3500, "MCLK_CODEC1", "F.Cu"),
        ("CODEC_3V3_A", 112.4000, 69.9000):
            (120.8531, 71.0092, "CODEC_3V3_A", "In2.Cu"),
    }
    second = alternate_targets.get(
        (net_name, round(first[0], 4), round(first[1], 4)),
        second,
    )
    # The right-edge PTH row has a narrow legal breakout that is much easier
    # for the grid search to discover from the header side.
    if (net_name == "CTRL_WIPER_12"
            and (round(second[0], 2), round(second[1], 2))
            == (163.04, 81.24)):
        first, second = second, first
    start_layer = layer_id(first[3], second[3])
    goal_layer = layer_id(second[3], first[3])
    distance = ((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2) ** 0.5
    print(f"Trying {net_name}: {first} -> {second}")
    width = width_for(net_name)
    local_router.TRACK_WIDTH = width
    local_router.TRACK_CLEARANCE_MARGIN = (
        0.18 if (
            net_name.startswith("CTRL_WIPER_") or net_name in {
            "CODEC_3V3_D", "PI_GPIO13", "PI_GPIO6"
        }) else 0.16
    )
    shutil.copy2(BOARD_PATH, BACKUP_PATH)
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    try:
        route_pad = {
            "BCLK": 9.0,
            "ADC_SD3_CODEC": 9.0,
            "MCLK_CODEC1": 12.0,
            "CONTROL_3V3": 9.0,
            "PI_GPIO6": 9.0,
            "PI_GPIO13": 12.0,
            "CODEC_3V3_A": 12.0,
            "CODEC_3V3_D": 12.0,
        }.get(net_name, min(12.0, max(3.0, distance * 0.35)))
        if net_name.startswith("CTRL_WIPER_"):
            # The Pi headers form a nearly continuous north/south barrier.
            # Give the long wiper-to-header links the entire board perimeter;
            # a 12 mm window clipped the open corridor above the 40-pin header.
            route_pad = 35.0
        if net_name == "CTRL_WIPER_12":
            waypoint = (142.925, 99.0625, pcbnew.F_Cu)
            local_router.route(
                board, net_name,
                (first[0], first[1], start_layer), waypoint,
                pad=route_pad, step=0.05,
            )
            local_router.route(
                board, net_name,
                (second[0], second[1], goal_layer), waypoint,
                pad=route_pad, step=0.025,
            )
        else:
            local_router.route(
                board,
                net_name,
                (first[0], first[1], start_layer),
                (second[0], second[1], goal_layer),
                pad=route_pad,
                step=0.05 if distance > 25.0 else 0.025,
            )
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(BOARD_PATH), board)
        new_violations, new_unconnected, _ = run_drc()
        if new_violations == 0 and new_unconnected < unconnected:
            accepted += 1
            print(
                f"Accepted {net_name}: unconnected {unconnected} -> "
                f"{new_unconnected}"
            )
            unconnected = new_unconnected
            continue
        print(
            f"Rejected {net_name}: violations {new_violations}, "
            f"unconnected {new_unconnected} (was {unconnected})"
        )
        shutil.copy2(
            BOARD_PATH,
            BOARD_PATH.with_name("gap_close_rejected.kicad_pcb"),
        )
        shutil.copy2(
            REPORT_PATH,
            REPORT_PATH.with_name("gap_close_rejected.rpt"),
        )
    except RuntimeError as error:
        print(f"Skipped {net_name}: {error}")
    shutil.copy2(BACKUP_PATH, BOARD_PATH)
    run_drc()
    failed.add(signature)
    if attempt_limit is not None and attempts >= attempt_limit:
        break

BACKUP_PATH.unlink(missing_ok=True)
print(
    f"Gap closer accepted {accepted} routes; "
    f"{len(parse_gaps())} real DRC gap records remain"
)
