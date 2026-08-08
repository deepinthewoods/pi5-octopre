#!/usr/bin/env python3
"""Derive routed SMT-header siblings from the verified THT HAT/AFE boards.

The original board directories are never modified.  The former plated header
landings become tented transition vias, allowing the new SMT tails to join the
already verified routing without changing any circuit net or pin number.
"""

from __future__ import annotations

from pathlib import Path
import shutil

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
HAT_SOURCE = ROOT / "boards" / "HAT_4L"
AFE_SOURCE = ROOT / "boards" / "AFE_2L"
HAT_TARGET = ROOT / "boards" / "HAT_4L_SMT"
AFE_TARGET = ROOT / "boards" / "AFE_2L_SMT"
# KiCad 10's SWIG bindings leave several non-owning wrappers tied to the board
# item lifetime during remove/add replacement.  Retain them until the derived
# boards have been saved so Python cannot finalize a still-referenced wrapper.
_SWIG_KEEPALIVE = []


def field(footprint: pcbnew.FOOTPRINT, name: str, value: str) -> None:
    if footprint.HasFieldByName(name):
        footprint.GetFieldByName(name).SetText(value)
    else:
        item = pcbnew.PCB_FIELD(
            footprint, footprint.GetNextFieldId(), name
        )
        item.SetText(value)
        item.SetVisible(False)
        footprint.AddField(item)


def mm(point: pcbnew.VECTOR2I) -> tuple[float, float]:
    return pcbnew.ToMM(point.x), pcbnew.ToMM(point.y)


def add_track(board: pcbnew.BOARD, net: pcbnew.NETINFO_ITEM, layer: int,
              start: tuple[float, float], end: tuple[float, float],
              width: float) -> None:
    if start == end:
        return
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(pcbnew.VECTOR2I_MM(*start))
    track.SetEnd(pcbnew.VECTOR2I_MM(*end))
    track.SetWidth(pcbnew.FromMM(width))
    track.SetLayer(layer)
    track.SetNet(net)
    board.Add(track)


def add_transition_via(board: pcbnew.BOARD, net: pcbnew.NETINFO_ITEM,
                       position: tuple[float, float]) -> None:
    for item in board.GetTracks():
        if (isinstance(item, pcbnew.PCB_VIA)
                and item.GetNetCode() == net.GetNetCode()
                and mm(item.GetPosition()) == position):
            return
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I_MM(*position))
    via.SetWidth(pcbnew.FromMM(0.50))
    via.SetDrill(pcbnew.FromMM(0.30))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net)
    board.Add(via)


def load_footprint(directory: Path, name: str) -> pcbnew.FOOTPRINT:
    footprint = pcbnew.FootprintLoad(str(directory), name)
    if footprint is None:
        raise RuntimeError(f"unable to load {directory / (name + '.kicad_mod')}")
    return footprint


def replace(board: pcbnew.BOARD, reference: str,
            footprint: pcbnew.FOOTPRINT,
            position: tuple[float, float], orientation: float,
            bottom: bool, value: str, mpn: str, manufacturer: str,
            lcsc: str) -> tuple[
                dict[str, tuple[float, float]],
                list[tuple[str, tuple[float, float], pcbnew.NETINFO_ITEM]],
            ]:
    old = board.FindFootprintByReference(reference)
    if old is None:
        raise RuntimeError(f"missing {reference}")
    old_positions = {pad.GetNumber(): mm(pad.GetPosition()) for pad in old.Pads()}
    old_nets = {pad.GetNumber(): pad.GetNetname() for pad in old.Pads()}
    old_path = old.GetPath()
    board.Remove(old)
    # Configure scalar properties before BOARD_ADD transfers ownership.  Layer
    # flipping, however, needs a board-owned footprint in KiCad 10.
    footprint.SetReference(reference)
    footprint.SetPath(old_path)
    footprint.SetPosition(pcbnew.VECTOR2I_MM(*position))
    footprint.SetValue(value)
    field(footprint, "MPN", mpn)
    field(footprint, "Manufacturer", manufacturer)
    field(footprint, "LCSC Part", lcsc)
    field(footprint, "Assembly", "JLCPCB SMT")
    for pad in footprint.Pads():
        number = pad.GetNumber()
        if number in old_nets:
            pad.SetNet(board.FindNet(old_nets[number]))
    board.Add(footprint)
    # pcbnew's Python binding does not clear the library object's ownership
    # bit here.  Without this, the local wrapper destroys the footprint when
    # replace() returns and leaves BOARD's item lists dangling.
    footprint.thisown = False
    owned = next(fp for fp in board.GetFootprints()
                 if fp.GetReference() == reference)
    if bottom:
        owned.SetLayerAndFlip(pcbnew.B_Cu)
    owned.SetOrientationDegrees(orientation)
    new_pads = [
        (pad.GetNumber(), mm(pad.GetPosition()), pad.GetNet())
        for pad in owned.Pads()
    ]
    _SWIG_KEEPALIVE.append((old, footprint, owned, old_path, old_nets))
    return old_positions, new_pads


def link_2x7(board: pcbnew.BOARD, reference: str,
             pads: list[tuple[str, tuple[float, float], pcbnew.NETINFO_ITEM]],
             old_positions: dict[str, tuple[float, float]], layer: int) -> None:
    for number, new, net in pads:
        if number not in old_positions:
            continue
        old = old_positions[number]
        add_transition_via(board, net, old)
        width = 0.30 if net.GetNetname() == "GND" else 0.16
        add_track(board, net, layer, new, old, width)


def derive_hat(board_path: Path) -> None:
    board = pcbnew.LoadBoard(str(board_path))
    pi = load_footprint(
        ROOT / "components" / "Liansheng" / "FH-00148",
        "FH-00148_Bottom",
    )
    old_pi, pi_pads = replace(
        board, "J10", pi, (132.50, 49.35), 0.0, True,
        "FH-00148", "FH-00148", "Liansheng", "C2685092",
    )
    # Each SMD tail sits outside its mating contact row.  Opposite offsets for
    # odd/even pins route around the other row's tented transition via.
    for number, new, net in pi_pads:
        if not number or number not in old_pi:
            continue
        old = old_pi[number]
        add_transition_via(board, net, old)
        offset = -0.72 if int(number) % 2 else 0.72
        jog_x = new[0] + offset
        width = 0.30 if net.GetNetname() in {"PI_5V", "PI_3V3", "GND"} else 0.16
        add_track(board, net, pcbnew.B_Cu, new, (jog_x, new[1]), width)
        add_track(board, net, pcbnew.B_Cu, (jog_x, new[1]),
                  (jog_x, old[1]), width)
        add_track(board, net, pcbnew.B_Cu, (jog_x, old[1]), old, width)

    male = load_footprint(
        Path("/usr/share/kicad/footprints/Connector_PinHeader_2.54mm.pretty"),
        "PinHeader_2x07_P2.54mm_Vertical_SMD",
    )
    old_afe, male_pads = replace(
        board, "J1", male, (154.27, 68.62), 0.0, False,
        "PZ254-2-07-S", "PZ254-2-07-S", "HCTL", "C3294465",
    )
    link_2x7(board, "J1", male_pads, old_afe, pcbnew.F_Cu)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(board_path), board)


def derive_afe(board_path: Path) -> None:
    board = pcbnew.LoadBoard(str(board_path))
    female = load_footprint(
        Path("/usr/share/kicad/footprints/Connector_PinSocket_2.54mm.pretty"),
        "PinSocket_2x07_P2.54mm_Vertical_SMD",
    )
    old_afe, female_pads = replace(
        board, "J1", female, (154.27, 68.62), 180.0, True,
        "2.54-2x7P SMD FEMALE", "2.54-2*7P", "BOOMELE", "C84005",
    )
    link_2x7(board, "J1", female_pads, old_afe, pcbnew.B_Cu)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(board_path), board)


def update_sources() -> None:
    hat_zen = HAT_TARGET / "HAT_4L.zen"
    new_hat_zen = HAT_TARGET / "HAT_4L_SMT.zen"
    text = hat_zen.read_text()
    text = text.replace(
        '@kicad-footprints/Connector_PinSocket_2.54mm.pretty/PinSocket_2x20_P2.54mm_Vertical.kicad_mod',
        '../../components/Liansheng/FH-00148/FH-00148_Bottom.kicad_mod',
    ).replace(
        'part=Part(mpn="2.54-2*20", manufacturer="ZHOURI"),\n'
        '    properties={"Value": "RASPBERRY PI 40-PIN SOCKET 8.5mm", "Assembly": "HAND SOLDER"},',
        'part=Part(mpn="FH-00148", manufacturer="Liansheng"),\n'
        '    properties={"Value": "FH-00148", "LCSC Part": "C2685092", "Assembly": "JLCPCB SMT"},',
    ).replace(
        '@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x07_P2.54mm_Vertical.kicad_mod',
        '@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x07_P2.54mm_Vertical_SMD.kicad_mod',
        1,
    ).replace(
        'part=Part(mpn="GENERIC-2X7-MALE-2.54-6MM", manufacturer="MANUAL FIT"),\n'
        '    properties={"Value": "AFE STACK 2x7 MALE 6mm", "Assembly": "HAND SOLDER"},',
        'part=Part(mpn="PZ254-2-07-S", manufacturer="HCTL"),\n'
        '    properties={"Value": "PZ254-2-07-S", "LCSC Part": "C3294465", "Assembly": "JLCPCB SMT"},',
    )
    new_hat_zen.write_text(text)
    hat_zen.unlink()

    afe_zen = AFE_TARGET / "AFE_2L.zen"
    new_afe_zen = AFE_TARGET / "AFE_2L_SMT.zen"
    text = afe_zen.read_text().replace(
        '@kicad-footprints/Connector_PinSocket_2.54mm.pretty/PinSocket_2x07_P2.54mm_Vertical.kicad_mod',
        '@kicad-footprints/Connector_PinSocket_2.54mm.pretty/PinSocket_2x07_P2.54mm_Vertical_SMD.kicad_mod',
        1,
    ).replace(
        'part=Part(mpn="B254M02-0B14P51-H85C32", manufacturer="JXTCONN"),\n'
        '    properties={"Value": "AFE STACK 2x7 SOCKET 8.5mm", "Assembly": "HAND SOLDER"},',
        'part=Part(mpn="2.54-2*7P", manufacturer="BOOMELE"),\n'
        '    properties={"Value": "2.54-2x7P SMD FEMALE", "LCSC Part": "C84005", "Assembly": "JLCPCB SMT"},',
    )
    new_afe_zen.write_text(text)
    afe_zen.unlink()

    for target, old_name, new_name, board_name in (
        (HAT_TARGET, "HAT_4L.zen", "HAT_4L_SMT.zen", "PI_HAT_8X2_HAT_R4_COST_4L_SMT"),
        (AFE_TARGET, "AFE_2L.zen", "AFE_2L_SMT.zen", "PI_HAT_8X2_AFE_R4_COST_2L_SMT"),
    ):
        config = target / "pcb.toml"
        cfg = config.read_text().replace(f'path = "{old_name}"', f'path = "{new_name}"')
        cfg = cfg.replace(
            cfg.split('name = "', 1)[1].split('"', 1)[0], board_name, 1
        )
        config.write_text(cfg)
        readme = target / "README.md"
        readme.write_text(
            readme.read_text()
            + "\n## SMT-header variant\n\n"
              "This sibling uses JLCPCB-assembled SMT headers. The original "
              "THT project remains in the non-`_SMT` directory. Tented vias "
              "at the former THT pad centres preserve the verified net mapping.\n"
        )


def main() -> None:
    for target in (HAT_TARGET, AFE_TARGET):
        if target.exists():
            raise RuntimeError(f"refusing to overwrite existing variant {target}")
    shutil.copytree(HAT_SOURCE, HAT_TARGET)
    shutil.copytree(AFE_SOURCE, AFE_TARGET)
    update_sources()
    derive_hat(HAT_TARGET / "layout" / "layout.kicad_pcb")
    derive_afe(AFE_TARGET / "layout" / "layout.kicad_pcb")
    print(f"Created {HAT_TARGET.relative_to(ROOT)} and {AFE_TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
