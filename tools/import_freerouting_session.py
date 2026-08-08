#!/usr/bin/env python3
"""Import only newly routed (non-protected) items from a Freerouting SES file."""

import re
from pathlib import Path
import sys

import pcbnew


TOKEN = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')


def parse_sexpr(text):
    tokens = TOKEN.findall(text)
    index = 0

    def parse_one():
        nonlocal index
        token = tokens[index]
        index += 1
        if token != "(":
            return token[1:-1] if token.startswith('"') else token
        result = []
        while tokens[index] != ")":
            result.append(parse_one())
        index += 1
        return result

    return parse_one()


def child(form, name):
    return next(item for item in form[1:] if isinstance(item, list) and item and item[0] == name)


def is_protected(form):
    return any(isinstance(item, list) and item[:2] == ["type", "protect"] for item in form)


def main(board_path, session_path, preserve_nets=(), only_nets=()):
    root = parse_sexpr(session_path.read_text())
    routes = child(root, "routes")
    resolution = child(routes, "resolution")
    # Specctra resolution is database units per named unit. For `(resolution
    # um 10)`, one coordinate count is 0.1 um = 0.0001 mm.
    scale_mm = (0.001 if resolution[1] == "um" else 25.4) / float(resolution[2])
    network = child(routes, "network_out")

    board = pcbnew.LoadBoard(str(board_path))
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu,
              "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu,
              "In3.Cu": pcbnew.In3_Cu, "In4.Cu": pcbnew.In4_Cu}
    added_tracks = 0
    added_vias = 0

    for net_form in network[1:]:
        if not isinstance(net_form, list) or net_form[0] != "net":
            continue
        net_name = net_form[1]
        if net_name in preserve_nets or (only_nets and net_name not in only_nets):
            continue
        net = board.FindNet(net_name)
        if net is None:
            raise RuntimeError(f"SES net not found on board: {net_name}")
        for item in net_form[2:]:
            if not isinstance(item, list) or is_protected(item):
                continue
            if item[0] == "wire":
                path = child(item, "path")
                layer = layers[path[1]]
                width = pcbnew.FromMM(float(path[2]) * scale_mm)
                coordinates = [float(value) * scale_mm for value in path[3:]]
                points = list(zip(coordinates[0::2], coordinates[1::2]))
                for start, end in zip(points, points[1:]):
                    track = pcbnew.PCB_TRACK(board)
                    track.SetStart(pcbnew.VECTOR2I_MM(start[0], -start[1]))
                    track.SetEnd(pcbnew.VECTOR2I_MM(end[0], -end[1]))
                    track.SetWidth(width)
                    track.SetLayer(layer)
                    track.SetNet(net)
                    board.Add(track)
                    added_tracks += 1
            elif item[0] == "via":
                match = re.search(r"_(\d+):(\d+)_um", item[1])
                if not match:
                    raise RuntimeError(f"cannot decode SES via padstack {item[1]}")
                via = pcbnew.PCB_VIA(board)
                via.SetPosition(pcbnew.VECTOR2I_MM(
                    float(item[2]) * scale_mm, -float(item[3]) * scale_mm
                ))
                via.SetWidth(pcbnew.FromMM(float(match.group(1)) / 1000.0))
                via.SetDrill(pcbnew.FromMM(float(match.group(2)) / 1000.0))
                via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                via.SetNet(net)
                board.Add(via)
                added_vias += 1

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(board_path), board)
    print(f"Imported {added_tracks} new tracks and {added_vias} vias from {session_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(
            "usage: import_freerouting_session.py BOARD.kicad_pcb ROUTE.ses "
            "[PRESERVE_NET ...] | --only NET [NET ...]"
        )
    arguments = sys.argv[3:]
    if arguments[:1] == ["--only"]:
        main(
            Path(sys.argv[1]), Path(sys.argv[2]),
            only_nets=frozenset(arguments[1:]),
        )
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]), frozenset(arguments))
