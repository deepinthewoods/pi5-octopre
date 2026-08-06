#!/usr/bin/env python3
"""Route the current KiCad ratsnest with the deterministic local grid router."""

import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import pcbnew

import route_hat_remaining as grid_router


ROOT = Path(__file__).resolve().parents[1]
LAYER_NAMES = {
    "F.Cu": pcbnew.F_Cu,
    "In2.Cu": pcbnew.In2_Cu,
    "B.Cu": pcbnew.B_Cu,
}


def item_net(description):
    match = re.search(r"\[([^]]+)\]", description)
    if not match:
        raise RuntimeError(f"cannot read net from: {description}")
    return match.group(1)


def item_layer(description):
    # A via or PTH pad can be entered from whichever signal layer is most
    # useful; return None and inherit the other endpoint's layer.
    if description.startswith("Via ") or description.startswith("PTH pad"):
        return None
    for name, layer in LAYER_NAMES.items():
        if f" on {name}" in description:
            return layer
    return None


def read_edges(board_path):
    with tempfile.NamedTemporaryFile(suffix=".json") as report:
        subprocess.run(
            ["kicad-cli", "pcb", "drc", "--format", "json",
             "--all-track-errors", "-o", report.name, str(board_path)],
            check=True, stdout=subprocess.DEVNULL,
        )
        data = json.load(report)

    edges = []
    seen = set()
    for violation in data["unconnected_items"]:
        a, b = violation["items"]
        net_a, net_b = item_net(a["description"]), item_net(b["description"])
        if net_a != net_b:
            raise RuntimeError(f"ratsnest edge crosses nets: {net_a} / {net_b}")
        pa = (float(a["pos"]["x"]), float(a["pos"]["y"]))
        pb = (float(b["pos"]["x"]), float(b["pos"]["y"]))
        key = (net_a, tuple(sorted((pa, pb))))
        if key in seen:
            continue
        seen.add(key)
        la, lb = item_layer(a["description"]), item_layer(b["description"])
        if la is None and lb is None:
            la = lb = pcbnew.F_Cu
        elif la is None:
            la = lb
        elif lb is None:
            lb = la
        distance = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        edges.append((distance, net_a, pa + (la,), pb + (lb,)))
    # Give long trunks first choice of the open channels; short local fanout
    # connections then fill around them.
    return sorted(edges, reverse=True)


def main(board_name, board_path=None):
    board_path = (Path(board_path) if board_path else
                  ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb")
    board = pcbnew.LoadBoard(str(board_path))
    grid_router.LAYERS = ((pcbnew.F_Cu, pcbnew.B_Cu) if board_name == "AFE"
                          else (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu))
    edges = read_edges(board_path)
    print(f"{board_name}: routing {len(edges)} ratsnest edges")
    skipped = []
    for index, (distance, net, start, goal) in enumerate(edges, start=1):
        print(f"[{index}/{len(edges)}] {net} ({distance:.1f} mm)")
        try:
            grid_router.route(
                board, net, start, goal,
                pad=(20.0 if board_name == "AFE" else 8.0), step=0.10,
            )
        except RuntimeError as error:
            print(f"SKIP: {error}")
            skipped.append(net)
            continue
        pcbnew.SaveBoard(str(board_path), board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(board_path), board)
    if skipped:
        print(f"{board_name}: deferred {len(skipped)} edges: {', '.join(skipped)}")


if __name__ == "__main__":
    if len(sys.argv) not in {2, 3} or sys.argv[1] not in {"HAT", "AFE"}:
        raise SystemExit("usage: route_r3_incremental.py HAT|AFE [board_path]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None)
