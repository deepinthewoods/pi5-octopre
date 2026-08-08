#!/usr/bin/env python3
"""Close residual HAT ratsnest branches with simple DRC-gated via escapes.

The bulk router leaves a number of short branches at fine-pitch parts.  This
helper derives the natural escape direction from the pad courtyard (or the
direction of an existing dangling track), tries a small set of one- and
two-via doglegs, and commits only candidates that reduce the ratsnest while
remaining completely clean under KiCad's project DRC rules.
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


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
IGNORED = {"lib_footprint_issues"}
LAYER_NAMES = {
    "F.Cu": pcbnew.F_Cu,
    "In1.Cu": pcbnew.In1_Cu,
    "In2.Cu": pcbnew.In2_Cu,
    "B.Cu": pcbnew.B_Cu,
}
ROUTE_LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
WIDTH = 0.12
VIA = 0.50
DRILL = 0.30


def run_drc(board: Path, report: Path) -> dict:
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--all-track-errors",
         "--severity-all", "--format", "json", "-o", str(report),
         str(board)],
        cwd=ROOT, check=False, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return json.loads(report.read_text(encoding="utf-8"))


def errors(report: dict) -> int:
    return sum(v["type"] not in IGNORED for v in report["violations"])


def net_from(text: str) -> str | None:
    match = re.search(r"\[([^]]+)]", text)
    return match.group(1) if match else None


def layer_from(text: str) -> int | None:
    matches = re.findall(r"on (F\.Cu|In1\.Cu|In2\.Cu|B\.Cu)", text)
    return LAYER_NAMES[matches[-1]] if matches else None


def normalize(vector: tuple[float, float]) -> tuple[float, float]:
    length = math.hypot(*vector)
    if length < 1e-9:
        return (1.0, 0.0)
    return (vector[0] / length, vector[1] / length)


def endpoint_escape(board: pcbnew.BOARD, net: str,
                    point: tuple[float, float], description: str,
                    other: tuple[float, float]) -> tuple[float, float]:
    """Return the most likely open copper channel leaving an endpoint."""
    pad_match = re.search(r"(?:PTH )?[Pp]ad \S+ \[[^]]+] of (\S+)", description)
    if pad_match:
        footprint = board.FindFootprintByReference(pad_match.group(1))
        if footprint is not None:
            position = footprint.GetPosition()
            centre = (pcbnew.ToMM(position.x), pcbnew.ToMM(position.y))
            radial = (point[0] - centre[0], point[1] - centre[1])
            if math.hypot(*radial) > 0.15:
                return normalize(radial)

    position = pcbnew.VECTOR2I_MM(*point)
    best = None
    for item in board.GetTracks():
        if isinstance(item, pcbnew.PCB_VIA) or item.GetNetname() != net:
            continue
        start, end = item.GetStart(), item.GetEnd()
        a = (pcbnew.ToMM(start.x), pcbnew.ToMM(start.y))
        b = (pcbnew.ToMM(end.x), pcbnew.ToMM(end.y))
        if math.dist(a, point) < 0.01:
            best = (point[0] - b[0], point[1] - b[1])
            break
        if math.dist(b, point) < 0.01:
            best = (point[0] - a[0], point[1] - a[1])
            break
    if best and math.hypot(*best) > 0.05:
        return normalize(best)
    return normalize((point[0] - other[0], point[1] - other[1]))


def is_pth(description: str) -> bool:
    return description.startswith("PTH pad")


def point_at(origin: tuple[float, float], direction: tuple[float, float],
             distance: float) -> tuple[float, float]:
    return (origin[0] + direction[0] * distance,
            origin[1] + direction[1] * distance)


def add_track(board: pcbnew.BOARD, net: str, layer: int,
              a: tuple[float, float], b: tuple[float, float]) -> None:
    if math.dist(a, b) < 0.005:
        return
    item = pcbnew.PCB_TRACK(board)
    item.SetStart(pcbnew.VECTOR2I_MM(*a))
    item.SetEnd(pcbnew.VECTOR2I_MM(*b))
    item.SetWidth(pcbnew.FromMM(WIDTH))
    item.SetLayer(layer)
    item.SetNet(board.FindNet(net))
    board.Add(item)


def add_via(board: pcbnew.BOARD, net: str,
            point: tuple[float, float]) -> None:
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(pcbnew.VECTOR2I_MM(*point))
    item.SetWidth(pcbnew.FromMM(VIA))
    item.SetDrill(pcbnew.FromMM(DRILL))
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(board.FindNet(net))
    board.Add(item)


def middle_paths(a: tuple[float, float], b: tuple[float, float]):
    yield (a, b)
    yield (a, (a[0], b[1]), b)
    yield (a, (b[0], a[1]), b)
    centre = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    normal = normalize((-(b[1] - a[1]), b[0] - a[0]))
    for offset in (0.4, -0.4, 0.8, -0.8, 1.5, -1.5, 2.5, -2.5,
                   4.0, -4.0):
        bend = point_at(centre, normal, offset)
        yield (a, bend, b)


def candidate_specs(board: pcbnew.BOARD, net: str,
                    a: tuple[float, float], b: tuple[float, float],
                    a_desc: str, b_desc: str):
    a_layer = layer_from(a_desc) or pcbnew.F_Cu
    b_layer = layer_from(b_desc) or pcbnew.F_Cu
    a_dir = endpoint_escape(board, net, a, a_desc, b)
    b_dir = endpoint_escape(board, net, b, b_desc, a)

    # Direct/native-layer paths remain the best answer where legal.
    if a_layer == b_layer:
        for path in middle_paths(a, b):
            yield ((a_layer, path),), ()

    distances = (0.45, 0.65, 0.85, 1.10, 1.40, 1.80, 2.30)
    alternate_layers = [layer for layer in ROUTE_LAYERS
                        if layer not in {a_layer, b_layer}]
    if pcbnew.In2_Cu not in alternate_layers:
        alternate_layers.insert(0, pcbnew.In2_Cu)

    # A PTH endpoint is itself a layer transition.  SMD/track endpoints get a
    # short native-layer escape and a standard 0.50/0.30 mm through via.
    for da in ((0.0,) if is_pth(a_desc) else distances):
        va = a if da == 0 else point_at(a, a_dir, da)
        for db in ((0.0,) if is_pth(b_desc) else distances):
            vb = b if db == 0 else point_at(b, b_dir, db)
            for middle_layer in alternate_layers:
                for middle in middle_paths(va, vb):
                    chains = []
                    vias = []
                    if da:
                        chains.append((a_layer, (a, va)))
                        vias.append(va)
                    if len(middle) > 1:
                        chains.append((middle_layer, middle))
                    if db:
                        chains.append((b_layer, (vb, b)))
                        vias.append(vb)
                    yield tuple(chains), tuple(dict.fromkeys(vias))

    # For endpoints already on different layers, one shared transition can
    # be smaller and cleaner than two escapes.
    if a_layer != b_layer:
        centre = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        for radius in (0.0, 0.5, 1.0, 1.8, 3.0):
            for angle in range(0, 360, 45):
                radians = math.radians(angle)
                via = (centre[0] + radius * math.cos(radians),
                       centre[1] + radius * math.sin(radians))
                yield ((a_layer, (a, via)), (b_layer, (via, b))), (via,)


def choices(report: dict, selected: set[str], skipped: set[tuple]) -> list[tuple]:
    result = []
    for connection in report["unconnected_items"]:
        if len(connection["items"]) != 2:
            continue
        first, second = connection["items"]
        net = net_from(first["description"])
        if (not net or net == "GND" or net_from(second["description"]) != net
                or selected and net not in selected):
            continue
        a = (float(first["pos"]["x"]), float(first["pos"]["y"]))
        b = (float(second["pos"]["x"]), float(second["pos"]["y"]))
        identity = (net, *(round(v, 4) for v in (*a, *b)))
        reverse = (net, *(round(v, 4) for v in (*b, *a)))
        if identity in skipped or reverse in skipped:
            continue
        result.append((math.dist(a, b), net, a, b,
                       first["description"], second["description"], identity))
    return sorted(result)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("nets", nargs="*")
    parser.add_argument("--max-accepted", type=int, default=100)
    parser.add_argument("--max-candidates", type=int, default=500)
    args = parser.parse_args()
    selected = set(args.nets)
    skipped: set[tuple] = set()
    accepted = 0

    with tempfile.TemporaryDirectory(prefix="hat-via-pairs-") as temp_name:
        temp = Path(temp_name)
        while accepted < args.max_accepted:
            before = run_drc(BOARD, temp / "before.json")
            if errors(before):
                raise RuntimeError("source board is not DRC clean")
            remaining = choices(before, selected, skipped)
            if not remaining:
                break
            _, net, a, b, a_desc, b_desc, identity = remaining[0]
            source_board = pcbnew.LoadBoard(str(BOARD))
            success = False
            tried = 0
            last = "no candidate"
            for chains, vias in candidate_specs(
                    source_board, net, a, b, a_desc, b_desc):
                tried += 1
                if tried > args.max_candidates:
                    break
                candidate = temp / "candidate.kicad_pcb"
                shutil.copy2(BOARD, candidate)
                shutil.copy2(BOARD.with_suffix(".kicad_pro"),
                             candidate.with_suffix(".kicad_pro"))
                board = pcbnew.LoadBoard(str(candidate))
                for layer, path in chains:
                    for start, end in zip(path, path[1:]):
                        add_track(board, net, layer, start, end)
                for point in vias:
                    if not any(is_pth(desc) and math.dist(point, endpoint) < 0.01
                               for desc, endpoint in ((a_desc, a), (b_desc, b))):
                        add_via(board, net, point)
                pcbnew.ZONE_FILLER(board).Fill(board.Zones())
                pcbnew.SaveBoard(str(candidate), board)
                after = run_drc(candidate, temp / "after.json")
                if (errors(after) == 0
                        and len(after["unconnected_items"])
                        < len(before["unconnected_items"])):
                    shutil.copy2(candidate, BOARD)
                    accepted += 1
                    success = True
                    print(f"ACCEPT {net} {a}->{b}: "
                          f"{len(before['unconnected_items'])}->"
                          f"{len(after['unconnected_items'])}, candidate {tried}",
                          flush=True)
                    break
                last = (f"opens {len(after['unconnected_items'])}, "
                        f"DRC {errors(after)}")
            if not success:
                skipped.add(identity)
                print(f"SKIP {net} {a}->{b} after {tried} candidates: {last}",
                      flush=True)

    final = run_drc(BOARD, BOARD.parent / "drc_via_router_progress.json")
    print(f"Via-pair routing complete: accepted {accepted}; "
          f"{errors(final)} violations, "
          f"{len(final['unconnected_items'])} unconnected")


if __name__ == "__main__":
    main()
