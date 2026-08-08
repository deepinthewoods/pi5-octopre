#!/usr/bin/env python3
"""Close short same-layer HAT ratsnest pairs with DRC-gated polylines."""

from __future__ import annotations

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
LAYERS = {"F.Cu": pcbnew.F_Cu, "In2.Cu": pcbnew.In2_Cu,
          "B.Cu": pcbnew.B_Cu}


def drc(board: Path, report: Path) -> dict:
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--all-track-errors",
         "--severity-all", "--format", "json", "-o", str(report),
         str(board)], cwd=ROOT, check=False, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return json.loads(report.read_text())


def errors(report: dict) -> int:
    return sum(v["type"] not in IGNORED for v in report["violations"])


def description_net(text: str) -> str | None:
    match = re.search(r"\[([^]]+)\]", text)
    return match.group(1) if match else None


def description_layer(text: str) -> int | None:
    match = re.search(r"on (F\.Cu|In2\.Cu|B\.Cu)", text)
    return LAYERS.get(match.group(1)) if match else None


def add_track(board: pcbnew.BOARD, net: str, layer: int,
              start: tuple[float, float], end: tuple[float, float],
              width: float = 0.12) -> None:
    if math.dist(start, end) < 1e-6:
        return
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net))
    board.Add(track)


def paths(a: tuple[float, float], b: tuple[float, float]):
    yield (a, b)
    yield (a, (a[0], b[1]), b)
    yield (a, (b[0], a[1]), b)
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = max(math.hypot(dx, dy), 1e-9)
    px, py = -dy / length, dx / length
    for offset in (0.25, -0.25, 0.5, -0.5, 1.0, -1.0,
                   1.5, -1.5, 2.0, -2.0, 3.0, -3.0):
        yield (a, (mx + px * offset, my + py * offset), b)


def main() -> None:
    skipped: set[tuple] = set()
    accepted = 0
    with tempfile.TemporaryDirectory(prefix="hat-direct-") as temporary:
        work = Path(temporary)
        while True:
            before = drc(BOARD, work / "before.json")
            if errors(before):
                raise RuntimeError("source board is not DRC clean")
            choices = []
            for connection in before["unconnected_items"]:
                if len(connection["items"]) != 2:
                    continue
                first, second = connection["items"]
                net = description_net(first["description"])
                if not net or net == "GND" or description_net(second["description"]) != net:
                    continue
                layer = description_layer(first["description"])
                if layer is None or layer != description_layer(second["description"]):
                    continue
                a = (float(first["pos"]["x"]), float(first["pos"]["y"]))
                b = (float(second["pos"]["x"]), float(second["pos"]["y"]))
                identity = (net, layer, *(round(v, 4) for v in (*a, *b)))
                if identity in skipped:
                    continue
                distance = math.dist(a, b)
                if distance <= 12.0:
                    choices.append((distance, net, layer, a, b, identity))
            if not choices:
                break
            _, net, layer, a, b, identity = min(choices)
            success = False
            failure = "no candidate"
            for number, vertices in enumerate(paths(a, b), 1):
                candidate = work / "candidate.kicad_pcb"
                shutil.copy2(BOARD, candidate)
                shutil.copy2(BOARD.with_suffix(".kicad_pro"),
                             candidate.with_suffix(".kicad_pro"))
                board = pcbnew.LoadBoard(str(candidate))
                for start, end in zip(vertices, vertices[1:]):
                    add_track(board, net, layer, start, end)
                pcbnew.ZONE_FILLER(board).Fill(board.Zones())
                pcbnew.SaveBoard(str(candidate), board)
                after = drc(candidate, work / "after.json")
                if (errors(after) == 0
                        and len(after["unconnected_items"])
                        < len(before["unconnected_items"])):
                    shutil.copy2(candidate, BOARD)
                    accepted += 1
                    success = True
                    print(f"ACCEPT {net} {a}->{b} path {number}: "
                          f"{len(before['unconnected_items'])}->"
                          f"{len(after['unconnected_items'])}")
                    break
                failure = (f"opens {len(after['unconnected_items'])}, "
                           f"DRC {errors(after)}")
            if not success:
                skipped.add(identity)
                print(f"SKIP {net} {a}->{b}: {failure}")

    final = drc(BOARD, BOARD.parent / "drc_direct_router_progress.json")
    print(f"Direct routing complete: accepted {accepted}; "
          f"{errors(final)} violations, "
          f"{len(final['unconnected_items'])} unconnected")


if __name__ == "__main__":
    main()
