#!/usr/bin/env python3
"""Generate the exact R4 HAT+AFE single-board circuit source."""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HAT = ROOT / "boards" / "HAT_4L" / "HAT_4L.zen"
AFE = ROOT / "boards" / "AFE_2L" / "AFE_2L.zen"
OUTPUT = ROOT / "boards" / "INTEGRATED_2L" / "INTEGRATED_2L.zen"


def remove_call_containing(text: str, needle: str, call="Component") -> str:
    """Remove one balanced call identified by text within it."""
    marker = text.index(needle)
    start = text.rfind(call + "(", 0, marker)
    if start < 0:
        raise RuntimeError(f"could not find {call} call for {needle!r}")
    depth = 0
    quote = None
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in "\"'":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                end = index + 1
                while end < len(text) and text[end] in " \t\r\n":
                    end += 1
                return text[:start] + text[end:]
    raise RuntimeError(f"unterminated Component call for {needle!r}")


def main():
    hat = HAT.read_text(encoding="utf-8")
    afe = AFE.read_text(encoding="utf-8")

    # The single PCB no longer needs the mating board-to-board connectors.
    hat = remove_call_containing(hat, 'name="J_AFE"')
    afe = remove_call_containing(
        afe, '"Value": "AFE STACK 2x10 SOCKET 8.5mm"'
    )
    hat = remove_call_containing(
        hat, 'name="PI_HAT_8X2_HAT_R4_COST_4L"', call="Board"
    )
    afe = remove_call_containing(
        afe, 'name="PI_HAT_8X2_AFE_R4_COST_2L"', call="Board"
    )

    # The Pi is below the integrated carrier.  Replace only this board's THT
    # socket with the tall Samtec SMD socket on B.Cu; the separate R4 HAT
    # sources and their released manufacturing files remain unchanged.
    old_pi_footprint = (
        'footprint=File("@kicad-footprints/Connector_PinSocket_2.54mm.pretty/'
        'PinSocket_2x20_P2.54mm_Vertical.kicad_mod"),'
    )
    new_pi_footprint = (
        'footprint=File("../../components/Samtec/'
        'SSM-120-L-DV-LC-M-TR/'
        'SSM-120-L-DV-LC-M-TR_Bottom.kicad_mod"),'
    )
    if hat.count(old_pi_footprint) != 1:
        raise RuntimeError("Raspberry Pi footprint declaration changed")
    hat = hat.replace(old_pi_footprint, new_pi_footprint, 1)
    old_pi_part = (
        'part=Part(mpn="2.54-2*20", manufacturer="ZHOURI"),\n'
        '    properties={"Value": "RASPBERRY PI 40-PIN SOCKET 8.5mm", '
        '"Assembly": "HAND SOLDER"},'
    )
    new_pi_part = (
        'part=Part(mpn="SSM-120-L-DV-LC-M-TR", manufacturer="Samtec"),\n'
        '    properties={\n'
        '        "Value": "RASPBERRY PI 40-PIN SMD SOCKET 7.37mm",\n'
        '        "Assembly": "JLCPCB GLOBAL SOURCING / CUSTOMER SUPPLIED",\n'
        '        "LCSC Part": "C5820990",\n'
        '    },'
    )
    if hat.count(old_pi_part) != 1:
        raise RuntimeError("Raspberry Pi part declaration changed")
    hat = hat.replace(old_pi_part, new_pi_part, 1)

    # Channels 7/8 are the two microphone alternate inputs on the AFE.  The
    # separate-board connector used pin position to bridge these differently
    # named local nets; the combined board names the direct copper explicitly.
    hat = hat.replace('alt_7 = Net("ALT_CH7")',
                      'alt_7 = Net("ALT_CH7_MIC")')
    hat = hat.replace('alt_8 = Net("ALT_CH8")',
                      'alt_8 = Net("ALT_CH8_MIC")')

    # Add only the AFE-specific constructors to the HAT's common preamble.
    anchor = ('CodecChannel = Module('
              '"../../modules/CodecChannel.zen")\n')
    additions = (
        'Mosfet = Module("@stdlib/generics/Mosfet.zen")\n'
        'TL074H = Module("../../components/Texas_Instruments/'
        'TL074HIDR/TL074HIDR.zen")\n'
        'AFEChannel = Module("../../modules/AFEChannel.zen")\n'
    )
    if anchor not in hat:
        raise RuntimeError("HAT constructor anchor changed")
    hat = hat.replace(anchor, anchor + additions, 1)

    # Drop the AFE imports/aliases, which are now supplied by the common
    # preamble, and its mechanical-only mounting/fiducial instances.
    afe = afe[afe.index('gnd = Ground("GND")'):]
    afe = re.sub(r'^MountingHole\([^\n]+\)\n?', '', afe,
                 flags=re.MULTILINE)
    afe = re.sub(r'^Fiducial\([^\n]+\)\n?', '', afe,
                 flags=re.MULTILINE)

    shared = {"gnd"}
    shared.update(f"sig_{index}" for index in range(1, 9))
    shared.update(f"alt_{index}" for index in range(1, 9))

    # Remove declarations for direct-connect nets so the AFE body uses the
    # HAT definitions in the same top-level scope.
    declaration = re.compile(r'^([A-Za-z_]\w*)\s*=.*$', re.MULTILINE)
    afe = declaration.sub(
        lambda match: "" if match.group(1) in shared else match.group(0),
        afe,
    )

    # Prefix every remaining AFE top-level variable and instance name.  This
    # is a mechanical namespace transformation; net-name strings and all
    # values/parts remain byte-for-byte identical to the verified AFE source.
    variables = {
        match.group(1) for match in declaration.finditer(afe)
        if match.group(1) not in shared
    }
    for name in sorted(variables, key=len, reverse=True):
        afe = re.sub(rf'\b{re.escape(name)}\b', f"afe_{name}", afe)
    afe = re.sub(r'(?m)^(\s*)name="', r'\1name="AFE_', afe)
    afe = re.sub(r'TestPoint\(name="', 'TestPoint(name="AFE_', afe)

    banner = '''

# ===========================================================================
# Integrated R4 AFE circuit
#
# SIG_CH1..8, ALT_CH1..6, ALT_CH7_MIC, ALT_CH8_MIC, and GND are direct copper
# connections in this design.  The two separate-board stack connectors are
# deliberately omitted; every functional R4 component and external interface
# is retained unchanged.
# ===========================================================================

'''
    board = '''

Board(
    name="PI_HAT_8X2_INTEGRATED_R4_2L_1590XX",
    layout_path="layout",
    layers=2,
    copper_finish="ENIG",
)
'''
    OUTPUT.write_text(
        hat.rstrip() + banner + afe.strip() + board,
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
