#!/usr/bin/env python3
"""Apply the reviewed R4 DNP flags to the generated KiCad boards.

Zener 0.3.56 preserves top-level DNP flags but currently drops DNP attributes
inside instantiated modules.  This post-generation step makes the final PCB,
assembly drawing, BOM, and CPL agree with the normative Zen sources.
"""

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]

DNP_PATHS = {
    "AFE": {"J_RJ45_BREAKOUT", "J_MIC1", "J_MIC2"},
    "HAT": {
        *(f"CODEC{n}.C{n}_LIN1_TWEAK.C" for n in range(1, 5)),
        *(f"CODEC{n}.C{n}_RIN1_TWEAK.C" for n in range(1, 5)),
        "R_ROOT_SDA_OPTION.R",
        "R_ROOT_SCL_OPTION.R",
        "J_FOOTSWITCH_BREAKOUT",
        "J_HEADPHONES_BREAKOUT",
        "J_LINE_OUT_BREAKOUT",
    },
}

CONNECTOR_SUBSTITUTIONS = {
    ("AFE", "J_AFE_TO_HAT"): {
        "mpn": "B254M02-0B20P51-H85C32",
        "manufacturer": "JXTCONN",
        "description": "AFE STACK 2x10 SOCKET 8.5mm",
    },
    ("AFE", "J_PICKUPS"): {
        "mpn": "2.54-2*8PPin",
        "manufacturer": "BOOMELE(Boom Precision Elec)",
        "description": "PICKUPS 1-8 / GND",
    },
    ("HAT", "J_AFE"): {
        "mpn": "B-2100S20P-B110",
        "manufacturer": "Ckmtw(Shenzhen Cankemeng)",
        "description": "AFE STACK 2x10 MALE 6mm",
    },
    ("HAT", "J_CONTROLS"): {
        "mpn": "B-2100S20P-B110",
        "manufacturer": "Ckmtw(Shenzhen Cankemeng)",
        "description": "16 ANALOG CONTROLS 2x10 MALE 6mm",
    },
    ("HAT", "J_PI"): {
        "mpn": "2.54-2*20",
        "manufacturer": "ZHOURI",
        "description": "RASPBERRY PI 40-PIN SOCKET 8.5mm",
    },
}

BREAKOUT_LANDING_DESCRIPTIONS = {
    ("AFE", "J_RJ45_BREAKOUT"): "RJ45 BREAKOUT 1x8 LANDING - DNP",
    ("HAT", "J_FOOTSWITCH_BREAKOUT"): "FOOTSWITCH RJ45 BREAKOUT 1x8 LANDING - DNP",
}


def set_field(footprint, field_items, name, value):
    """Set a KiCad field, creating a hidden user field when Zen omitted it."""
    field = field_items.get(name)
    if field is None:
        field = pcbnew.PCB_FIELD(
            footprint, footprint.GetNextFieldId(), name
        )
        field.SetVisible(False)
        field = footprint.AddField(field)
        field_items[name] = field
    field.SetText(value)


for board_name, required_paths in DNP_PATHS.items():
    board_path = ROOT / "boards" / board_name / "layout" / "layout.kicad_pcb"
    board = pcbnew.LoadBoard(str(board_path))
    found = set()
    for footprint in board.GetFootprints():
        field_items = {field.GetName(): field for field in footprint.GetFields()}
        fields = {name: field.GetText() for name, field in field_items.items()}
        path = fields.get("Path", "")
        # BOM-freeze substitution: stocked electrical/footprint equivalent.
        if board_name == "AFE" and path == "F1_INPUT":
            footprint.SetValue("FSMD010-1206-R")
            set_field(footprint, field_items, "Mpn", "FSMD010-1206-R")
            set_field(footprint, field_items, "Manufacturer",
                      "Fuzetec Technology")
        substitution = CONNECTOR_SUBSTITUTIONS.get((board_name, path))
        if substitution:
            footprint.SetValue(substitution["mpn"])
            set_field(footprint, field_items, "Mpn", substitution["mpn"])
            set_field(footprint, field_items, "Manufacturer",
                      substitution["manufacturer"])
            set_field(footprint, field_items, "Description",
                      substitution["description"])
        landing_description = BREAKOUT_LANDING_DESCRIPTIONS.get((board_name, path))
        if landing_description:
            footprint.SetValue(landing_description)
            set_field(footprint, field_items, "Mpn", "")
            set_field(footprint, field_items, "Manufacturer", "")
            set_field(footprint, field_items, "Description",
                      landing_description)
        if path in required_paths:
            footprint.SetAttributes(footprint.GetAttributes() | pcbnew.FP_DNP)
            found.add(path)
    missing = required_paths - found
    if missing:
        raise RuntimeError(
            f"{board_name}: missing DNP footprints: {', '.join(sorted(missing))}"
        )
    # JLC's KiCad workflow uses the drill/place origin for both Gerber and
    # placement exports. Set it to the physical lower-left board bound so all
    # CPL coordinates are positive. The AFE has room to identify that origin
    # on silkscreen; the dense HAT keeps the note on Dwgs.User so it cannot
    # obscure a solder-mask opening.
    aux_origin = pcbnew.VECTOR2I_MM(100.0, 100.0)
    board.GetDesignSettings().SetAuxOrigin(aux_origin)
    if board_name == "HAT":
        # Keep the single compact rear identifier.  Earlier routing passes
        # retained two superseded long labels which obscured the revision.
        for drawing in board.GetDrawings():
            if (isinstance(drawing, pcbnew.PCB_TEXT)
                    and drawing.GetText() in ("PI HAT 8x2 AUDIO", "R1  2026-08")):
                drawing.SetLayer(pcbnew.Dwgs_User)
                drawing.SetMirrored(False)
    origin_label = "PNP 0,0 = LOWER LEFT"
    item = next((item for item in board.GetDrawings()
                 if isinstance(item, pcbnew.PCB_TEXT)
                 and item.GetText() == origin_label), None)
    if item is None:
        item = pcbnew.PCB_TEXT(board)
        item.SetText(origin_label)
        board.Add(item)
    item.SetLayer(pcbnew.B_SilkS if board_name == "AFE" else pcbnew.Dwgs_User)
    item.SetMirrored(board_name == "AFE")
    item.SetPosition(pcbnew.VECTOR2I_MM(
        132.0 if board_name == "AFE" else 118.0,
        98.5 if board_name == "AFE" else 97.0,
    ))
    item.SetTextSize(pcbnew.VECTOR2I_MM(0.8, 0.8))
    item.SetTextThickness(pcbnew.FromMM(0.15))

    pcbnew.SaveBoard(str(board_path), board)
    total = sum(bool(fp.GetAttributes() & pcbnew.FP_DNP)
                for fp in board.GetFootprints())
    print(f"{board_name}: {total} PCB footprints marked DNP")
