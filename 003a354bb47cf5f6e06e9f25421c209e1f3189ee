#!/usr/bin/env python3
"""Route the HAT's ordered 16-channel ADS7830 controller bus."""

import argparse
from pathlib import Path

import pcbnew

from route_hat_remaining import add_track, add_via


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOARD = ROOT / "boards/HAT/layout/layout.kicad_pcb"


def point(pad):
    position = pad.GetPosition()
    return pcbnew.ToMM(position.x), pcbnew.ToMM(position.y)


def find_net_pad(footprints, net):
    matches = [pad for footprint in footprints for pad in footprint.Pads()
               if pad.GetNetname() == net]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {net} pad, found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", nargs="?", type=Path, default=DEFAULT_BOARD)
    parser.add_argument(
        "--clear-only", action="store_true",
        help="remove controller-net copper and leave the nets for another router",
    )
    args = parser.parse_args()

    board = pcbnew.LoadBoard(str(args.board))
    old_items = [item for item in board.GetTracks()
                 if item.GetNetname().startswith("CTRL_WIPER_")]
    for item in old_items:
        board.Remove(item)

    if args.clear_only:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(str(args.board), board)
        print(f"HAT: removed {len(old_items)} controller tracks/vias")
        return

    adcs = [board.FindFootprintByReference(ref) for ref in ("U6", "U7")]
    arrays = [board.FindFootprintByReference(ref)
              for ref in ("C72", "C73", "C74", "C75")]
    connector = board.FindFootprintByReference("J2")
    if any(footprint is None for footprint in adcs + arrays + [connector]):
        raise RuntimeError("R3 controller footprints are not present")

    # One narrow lane per connector row fits between the AFE stack header and
    # controller header. Odd channels use In2.Cu and even channels use F.Cu,
    # so each pair can leave the two-column connector without crossing.
    lane_x = [156.70 + 0.43 * index for index in range(8)]
    via_y = 90.20

    for number in range(1, 17):
        net = f"CTRL_WIPER_{number:02d}"
        adc_pad = find_net_pad(adcs, net)
        array_pad = find_net_pad(arrays, net)
        header_pad = next(pad for pad in connector.Pads()
                          if pad.GetNetname() == net)
        adc = point(adc_pad)
        array = point(array_pad)
        header = point(header_pad)
        transition = (adc[0], via_y)
        row = (number - 1) // 2
        lane = lane_x[row]
        fan_y = 86.70 + 0.38 * row

        # The compact capacitor-array signal pads and ADC inputs have the same
        # left-to-right order. Escape the close-pitch array pads vertically
        # before fanning into the ADC row, avoiding adjacent array pads.
        array_escape = (array[0], 87.90)
        adc_escape = (adc[0], 88.30)
        add_track(board, net, pcbnew.B_Cu, array, array_escape)
        add_track(board, net, pcbnew.B_Cu, array_escape, adc_escape)
        add_track(board, net, pcbnew.B_Cu, adc_escape, adc)
        add_track(board, net, pcbnew.B_Cu, adc, transition)
        add_via(board, net, transition)

        layer = pcbnew.In2_Cu if number % 2 else pcbnew.F_Cu
        source_escape = (adc[0], 90.70)
        add_track(board, net, layer, transition, source_escape)
        add_track(board, net, layer, source_escape, (lane, fan_y))
        if number % 2:
            # Odd pins are the connector's left column and can be approached
            # directly from the inter-header lane.
            add_track(board, net, layer, (lane, fan_y),
                      (lane, header[1]))
            add_track(board, net, layer, (lane, header[1]), header)
        else:
            # Reach each right-column pad through the midpoint between rows,
            # avoiding the paired left-column PTH pad.
            midpoint_y = header[1] + 1.27
            add_track(board, net, layer, (lane, fan_y),
                      (lane, midpoint_y))
            add_track(board, net, layer, (lane, midpoint_y),
                      (162.20, midpoint_y))
            add_track(board, net, layer, (162.20, midpoint_y), header)

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(args.board), board)
    print(f"HAT: replaced {len(old_items)} controller tracks/vias; routed 16 channels")


if __name__ == "__main__":
    main()
