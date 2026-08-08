#!/usr/bin/env python3
"""Close HAT ratsnest pairs one at a time with DRC-gated grid routes.

The bulk router is deliberately not allowed to disturb the verified controller
fan-out.  This helper consumes KiCad's current unconnected-pair report, tries
the shortest remaining non-ground branch first, and commits a candidate only
when it reduces the total ratsnest without adding a fabrication DRC error.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import pcbnew

import route_hat_remaining as grid


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
IGNORED_DRC = {"lib_footprint_issues"}
LAYER_BY_NAME = {
    "F.Cu": pcbnew.F_Cu,
    "In1.Cu": pcbnew.In1_Cu,
    "In2.Cu": pcbnew.In2_Cu,
    "B.Cu": pcbnew.B_Cu,
}


def run_drc(board: Path, report: Path) -> dict:
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--all-track-errors", "--severity-all",
         "--format", "json", "-o", str(report), str(board)],
        cwd=ROOT,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return json.loads(report.read_text(encoding="utf-8"))


def real_violations(report: dict) -> int:
    return sum(item["type"] not in IGNORED_DRC for item in report["violations"])


def item_net(description: str) -> str | None:
    match = re.search(r"\[([^]]+)\]", description)
    return match.group(1) if match else None


def item_layer(description: str, default: int) -> int:
    matches = re.findall(r"(?:on |Via \[[^]]+\] on )([FBI][^. ]*\.Cu)", description)
    for name in reversed(matches):
        if name in LAYER_BY_NAME:
            return LAYER_BY_NAME[name]
    return default


def candidates(report: dict, skipped: set[tuple],
               selected: set[str]) -> list[tuple]:
    result = []
    for connection in report["unconnected_items"]:
        if len(connection["items"]) != 2:
            continue
        first, second = connection["items"]
        net = item_net(first["description"])
        if (not net or net == "GND" or item_net(second["description"]) != net
                or selected and net not in selected):
            continue
        a = (float(first["pos"]["x"]), float(first["pos"]["y"]))
        b = (float(second["pos"]["x"]), float(second["pos"]["y"]))
        identity = (net, *(round(value, 4) for value in (*a, *b)))
        reverse = (net, *(round(value, 4) for value in (*b, *a)))
        if identity in skipped or reverse in skipped:
            continue
        distance = math.hypot(a[0] - b[0], a[1] - b[1])
        result.append((distance, net, a, b, first["description"],
                       second["description"], identity))
    return sorted(result)


def width_for(net: str) -> float:
    if net in {"PI_5V", "PI_5V_FUSED", "PI_3V3"}:
        return 0.30
    # Cleanup branches leaving 0.45/0.50 mm pitch ICs need a legal neck-down.
    # JLC's ordinary 4-layer process accepts 0.12 mm tracks, and the wider
    # upstream power/audio trunks remain untouched.
    if net in {"CODEC_3V3_A", "CODEC_3V3_D", "CODEC_3V3_HP",
               "CONTROL_3V3"}:
        return 0.12
    if (net.startswith(("SIG_CH", "ALT_CH", "CODEC"))
            and "I2C" not in net and "MCLK" not in net):
        return 0.16
    return 0.12


def escaped_endpoint(board: pcbnew.BOARD, net: str,
                     point: tuple[float, float], description: str,
                     distance: float) -> tuple[float, float]:
    """Add a short radial SMD-pad escape and return its outer endpoint."""
    if description.startswith("PTH pad") or "Pad " not in description:
        return point
    match = re.search(r" of (\S+) on (?:F|B)\.Cu", description)
    if not match:
        return point
    footprint = board.FindFootprintByReference(match.group(1))
    if footprint is None:
        return point
    centre = footprint.GetPosition()
    centre_xy = (pcbnew.ToMM(centre.x), pcbnew.ToMM(centre.y))
    dx, dy = point[0] - centre_xy[0], point[1] - centre_xy[1]
    length = math.hypot(dx, dy)
    if length < 0.15:
        return point
    # Fine-pitch perimeter pads leave normal to the nearest package edge, not
    # diagonally away from the package centre. Use the dominant component-axis
    # displacement to follow that clear pad channel.
    if abs(dx) >= abs(dy):
        direction = (1.0 if dx > 0 else -1.0, 0.0)
    else:
        direction = (0.0, 1.0 if dy > 0 else -1.0)
    escaped = (point[0] + direction[0] * distance,
               point[1] + direction[1] * distance)
    layer = item_layer(description, pcbnew.F_Cu)
    grid.add_track(board, net, layer, point, escaped)
    return escaped


def nearest_existing_via(board: pcbnew.BOARD, net: str,
                         point: tuple[float, float]) -> tuple[float, float] | None:
    candidates = []
    for item in board.GetTracks():
        if not isinstance(item, pcbnew.PCB_VIA) or item.GetNetname() != net:
            continue
        position = item.GetPosition()
        xy = (pcbnew.ToMM(position.x), pcbnew.ToMM(position.y))
        candidates.append((math.dist(point, xy), xy))
    return min(candidates)[1] if candidates else None


def simplify_collinear(points, tolerance=0.0):
    """Collapse only exactly collinear grid points.

    The general router's RDP smoothing is useful for bulk routing, but a
    smoothed chord can leave the set of individually clearance-checked grid
    cells.  For DRC-gated cleanup we retain every turn so accepted paths stay
    inside the searched clearance corridor.
    """
    result = [points[0]]
    for point in points[1:]:
        if len(result) > 1:
            a, b = result[-2], result[-1]
            first = (b[0] - a[0], b[1] - a[1])
            second = (point[0] - b[0], point[1] - b[1])
            cross = first[0] * second[1] - first[1] * second[0]
            forward = first[0] * second[0] + first[1] * second[1]
            if abs(cross) < 1e-9 and forward >= 0:
                result[-1] = point
                continue
        result.append(point)
    return result


def attempt_route(source: Path, target: Path, entry: tuple, attempt: int) -> None:
    _, net, a, b, a_description, b_description, _ = entry
    shutil.copy2(source, target)
    shutil.copy2(source.with_suffix(".kicad_pro"), target.with_suffix(".kicad_pro"))
    fp_table = source.parent / "fp-lib-table"
    if fp_table.exists():
        shutil.copy2(fp_table, target.parent / "fp-lib-table")
    board = pcbnew.LoadBoard(str(target))
    grid.simplify = simplify_collinear
    grid.TRACK_WIDTH = width_for(net)
    grid.VIA_DIAMETER = 0.50
    grid.VIA_DRILL = 0.30
    # HitTest expands an obstacle by this centre-line margin.  Include the
    # 0.10 mm board clearance plus half of the new trace width and a small
    # numerical guard; the former fixed 0.20 mm margin trapped fine-pitch IC
    # pads inside their own fan-out keepout.
    base_margin = 0.11 + grid.TRACK_WIDTH / 2
    grid.TRACK_CLEARANCE_MARGIN = (
        base_margin + 0.02,
        base_margin + 0.04,
        base_margin,
        base_margin,
        base_margin,
        base_margin,
        base_margin,
        base_margin,
    )[attempt]
    grid.VIA_CLEARANCE_MARGIN = (
        0.38, 0.42, 0.45, 0.42, 0.38, 0.38, 0.38, 0.38
    )[attempt]
    start_default = pcbnew.F_Cu if attempt != 2 else pcbnew.B_Cu
    goal_default = pcbnew.F_Cu if attempt == 0 else pcbnew.B_Cu
    start = (*a, item_layer(a_description, start_default))
    goal = (*b, item_layer(b_description, goal_default))
    # A dangling-track marker is merely KiCad's nearest point on an already
    # routed component. When that component contains a through-via, target the
    # via on the open inner layer instead; this avoids trying to force another
    # transition into a congested surface-track endpoint.
    if a_description.startswith("Track "):
        via = nearest_existing_via(board, net, a)
        if via is not None:
            start = (*via, pcbnew.In1_Cu)
    if b_description.startswith("Track "):
        via = nearest_existing_via(board, net, b)
        if via is not None:
            goal = (*via, pcbnew.In1_Cu)
    if attempt >= 2:
        escape_distance = (1.40, 1.80, 2.40, 1.00, 0.70, 0.45)[attempt - 2]
        if not a_description.startswith("Track "):
            escaped_a = escaped_endpoint(
                board, net, a, a_description, escape_distance
            )
            start = (*escaped_a, start[2])
        if not b_description.startswith("Track "):
            escaped_b = escaped_endpoint(
                board, net, b, b_description, escape_distance
            )
            goal = (*escaped_b, goal[2])
    local_same_layer = (
        start[2] == goal[2]
        and math.hypot(a[0] - b[0], a[1] - b[1]) <= 6.0
    )
    if attempt < 2 and local_same_layer:
        # Keep short local joins on their native component layer.  Allowing a
        # maze search to leave and immediately re-enter that layer creates
        # unnecessary through-vias among the fine-pitch pads and nearby
        # decouplers, where drill clearance is the limiting rule.
        grid.LAYERS = (start[2],)
    elif local_same_layer:
        # One opposite-side excursion is sufficient for a short blocked join;
        # excluding In2 avoids a second, electrically redundant through-via.
        # In1 is normally a stitched ground plane, but a short residual trace
        # here leaves far more copper intact than a long surface-layer detour.
        # The finished zone fill pours around the accepted DRC-clean path.
        other = pcbnew.In1_Cu
        grid.LAYERS = (start[2], other)
    else:
        grid.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu,
                       pcbnew.In2_Cu, pcbnew.B_Cu)
    step = (0.10, 0.075, 0.075, 0.075, 0.075, 0.075, 0.075, 0.075)[attempt]
    pad = (4.0, 8.0, 10.0, 12.0, 14.0, 14.0, 14.0, 14.0)[attempt]
    grid.route(board, net, start, goal, pad=pad, step=step)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(target), board)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("nets", nargs="*")
    parser.add_argument("--max-accepted", type=int, default=100)
    args = parser.parse_args()
    skipped: set[tuple] = set()
    accepted = 0

    with tempfile.TemporaryDirectory(prefix="hat-drc-pairs-") as temporary:
        work = Path(temporary)
        while accepted < args.max_accepted:
            before = run_drc(BOARD, work / "before.json")
            before_opens = len(before["unconnected_items"])
            before_errors = real_violations(before)
            if before_errors:
                raise RuntimeError(f"source board has {before_errors} real DRC violations")
            remaining = candidates(before, skipped, set(args.nets))
            if not remaining:
                break
            entry = remaining[0]
            _, net, a, b, _, _, identity = entry
            accepted_this_pair = False
            failure = "no candidate"
            # A fine-pitch SMD pad is intentionally allowed as the unchecked
            # A* source so the first move can escape its own pad envelope.
            # The same pad is often unreachable when used as the goal because
            # every clearance-checked cell immediately around it is blocked.
            # Try both electrical directions at each grid resolution.
            orientations = (entry, (
                entry[0], entry[1], entry[3], entry[2],
                entry[5], entry[4], entry[6],
            ))
            for trial in range(16):
                attempt = trial // 2
                directed_entry = orientations[trial % 2]
                candidate = work / "candidate.kicad_pcb"
                try:
                    attempt_route(BOARD, candidate, directed_entry, attempt)
                except RuntimeError as error:
                    failure = str(error)
                    continue
                after = run_drc(candidate, work / "after.json")
                after_opens = len(after["unconnected_items"])
                after_errors = real_violations(after)
                if after_errors == 0 and after_opens < before_opens:
                    shutil.copy2(candidate, BOARD)
                    accepted += 1
                    accepted_this_pair = True
                    print(
                        f"ACCEPT {net} {a}->{b}: "
                        f"opens {before_opens}->{after_opens} "
                        f"(attempt {attempt + 1}, "
                        f"{'reverse' if trial % 2 else 'forward'})"
                    )
                    break
                failure = f"opens {before_opens}->{after_opens}, DRC {after_errors}"
            if not accepted_this_pair:
                skipped.add(identity)
                print(f"SKIP {net} {a}->{b}: {failure}")

    final_report = BOARD.parent / "drc_pair_router_progress.json"
    final = run_drc(BOARD, final_report)
    print(
        f"Pair routing complete: accepted {accepted}; "
        f"{real_violations(final)} violations, "
        f"{len(final['unconnected_items'])} unconnected"
    )


if __name__ == "__main__":
    main()
