#!/usr/bin/env python3
"""Finish the few R3 HAT joins that need fine-pitch hand routing."""

from pathlib import Path
import math

import pcbnew

from route_hat_remaining import route


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards/HAT/layout/layout.kicad_pcb"


def mm(point):
    return pcbnew.VECTOR2I_MM(*point)


def point(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def same_point(a, b, tolerance=0.002):
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= tolerance


def remove_track(board, tracks, net, layer, start, end, required=False):
    for item in tracks:
        if isinstance(item, pcbnew.PCB_VIA):
            continue
        if item.GetNetname() != net or item.GetLayer() != layer:
            continue
        a, b = point(item.GetStart()), point(item.GetEnd())
        if ((same_point(a, start) and same_point(b, end))
                or (same_point(a, end) and same_point(b, start))):
            board.Remove(item)
            return True
    if required:
        raise RuntimeError(f"track to replace was not found: {net} {start} -> {end}")
    return False


def add_track(board, net, layer, start, end, width=0.16):
    if same_point(start, end):
        return
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(mm(start))
    track.SetEnd(mm(end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(board.FindNet(net))
    board.Add(track)


def add_path(board, net, layer, points):
    for start, end in zip(points, points[1:]):
        add_track(board, net, layer, start, end)


def add_via(board, net, position, diameter=0.35, drill=0.15):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(mm(position))
    via.SetWidth(pcbnew.FromMM(diameter))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(board.FindNet(net))
    board.Add(via)


def remove_via(board, tracks, net, position):
    for item in tracks:
        if (isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == net
                and same_point(point(item.GetPosition()), position)):
            board.Remove(item)
            return True
    return False


def main():
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    tracks = list(board.GetTracks())

    # Move the long PI_3V3 rear-layer segment below the codec-4 SCL via.  The
    # restored R2 straight segment was 0.089 mm short of the drill-clearance
    # requirement after the R3 mux escape was rebuilt.
    pi_start = (132.0562, 52.1362)
    pi_end = (138.0901, 52.1362)
    remove_track(board, tracks, "PI_3V3", pcbnew.B_Cu, pi_start, pi_end)
    for start, end in zip(
        (pi_start, (136.10, 52.35), (137.10, 52.35)),
        ((136.10, 52.35), (137.10, 52.35), pi_end),
    ):
        remove_track(board, tracks, "PI_3V3", pcbnew.B_Cu, start, end)
    for start, end in zip(
        (pi_start, (136.00, 53.10), (138.25, 53.10)),
        ((136.00, 53.10), (138.25, 53.10), pi_end),
    ):
        remove_track(board, tracks, "PI_3V3", pcbnew.B_Cu, start, end)
    add_path(board, "PI_3V3", pcbnew.B_Cu,
             (pi_start, (134.30, 52.25), (137.90, 52.25), pi_end))

    # Lift this short SDA diagonal away from U9 pad 3 while retaining both of
    # the grid-router endpoints.
    sda_start = (129.52, 56.80)
    sda_end = (129.32, 56.60)
    remove_track(board, tracks, "CODEC1_I2C_SDA", pcbnew.F_Cu,
                 sda_start, sda_end)
    remove_track(board, tracks, "CODEC1_I2C_SDA", pcbnew.F_Cu,
                 sda_start, (129.50, 56.62))
    remove_track(board, tracks, "CODEC1_I2C_SDA", pcbnew.F_Cu,
                 (129.50, 56.62), sda_end)
    add_path(board, "CODEC1_I2C_SDA", pcbnew.F_Cu,
             (sda_start, (129.48, 56.73), sda_end))

    # Discard the first crowded local ADC_SD1 attempt.  The two components are
    # joined below, using the clear outer path between J6 and TP4.
    for start, end in (
        ((128.6494, 54.3804), (129.20, 53.83)),
        ((129.20, 53.83), (130.00, 53.83)),
        ((130.00, 53.83), (130.6179, 52.4119)),
    ):
        remove_track(board, tracks, "ADC_SD1", pcbnew.In2_Cu, start, end)

    # The last two array-to-ADC links leave their rear pads through filled,
    # capped 0.35/0.15 mm vias.  This avoids crossing the adjacent 0.65 mm
    # ADC pads on B.Cu.
    for net, layer, array_pad, adc_pad in (
        ("CTRL_WIPER_08", pcbnew.In2_Cu,
         (154.77, 87.40), (155.275, 89.1375)),
        ("CTRL_WIPER_11", pcbnew.F_Cu,
         (157.70, 87.40), (159.025, 89.1375)),
    ):
        remove_track(board, tracks, net, layer, array_pad, adc_pad)
        remove_via(board, tracks, net, adc_pad)
        add_via(board, net, adc_pad)
        add_track(board, net, layer, array_pad, adc_pad)

    # Reload before invoking the grid router: removing objects invalidates
    # KiCad's SWIG track iterator in the current process.
    pcbnew.SaveBoard(str(BOARD_PATH), board)

    board = pcbnew.LoadBoard(str(BOARD_PATH))
    adc_vias = [item for item in board.GetTracks()
                if isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetname() == "ADC_SD1"]
    if len(adc_vias) < 8:
        route(board, "ADC_SD1",
              (126.15, 48.77, pcbnew.F_Cu),
              (120.00, 75.50, pcbnew.F_Cu),
              pad=12.0, step=0.10)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(BOARD_PATH), board)
    print("Finished HAT R3 fine-pitch routes and two clearance repairs")


if __name__ == "__main__":
    main()
