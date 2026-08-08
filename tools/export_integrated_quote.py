#!/usr/bin/env python3
"""Export a JLCPCB quote-only package for the unfinished integrated 2-layer board.

This deliberately permits the four documented open connections.  It must not be
used as the production-release exporter: any other DRC violation or a change to
the known-open set aborts the build.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export_manufacturing as common  # noqa: E402


NAME = "INTEGRATED_2L"
REVISION = "QUOTE-ONLY-R0"
BOARD_DIR = ROOT / "boards" / NAME
BOARD_PATH = BOARD_DIR / "layout" / "layout.kicad_pcb"
RELEASE = ROOT / "manufacturing" / "quote" / f"{NAME}_{REVISION}"
COMPLETE_ZIP = ROOT / "manufacturing" / f"pi-hat-8x2-{NAME}-{REVISION}.zip"

KNOWN_OPEN_NETS = {
    "CODEC_3V3_D",
    "LRCK",
    "CODEC4.CODEC4_RIN2_FILTERED",
    "CODEC4_I2C_SDA",
}

LAYERS = [
    "F.Cu", "B.Cu", "F.Paste", "B.Paste", "F.Silkscreen",
    "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts",
]


def run(args: list[str], *, capture: bool = False) -> str:
    print("+", " ".join(args))
    result = subprocess.run(
        args, cwd=ROOT, text=True, capture_output=capture, check=True
    )
    return (result.stdout + result.stderr) if capture else ""


def write_csv(path: Path, headers: list[str], rows: list[dict[str, object]]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def is_dnp(fp) -> bool:
    return bool(fp.GetAttributes() & pcbnew.FP_DNP)


def is_smt_quote_part(fp, data: dict[str, str]) -> bool:
    attrs = fp.GetAttributes()
    return bool(
        attrs & pcbnew.FP_SMD
        and not is_dnp(fp)
        and not attrs & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        and data.get("Mpn")
    )


def part_record(fp) -> dict[str, object]:
    data = common.fields(fp)
    mpn = data.get("Mpn", "")
    lcsc = data.get("LCSC Part", "") or common.LCSC.get(mpn, "")
    smt = is_smt_quote_part(fp, data)
    explicit = data.get("Assembly", "")
    if is_dnp(fp):
        assembly = "DNP"
    elif explicit:
        assembly = explicit
    elif smt:
        assembly = "JLCPCB SMT"
    elif mpn:
        assembly = "HAND SOLDER / SPECIAL-PROCESS QUOTE"
    else:
        assembly = "PCB FEATURE"
    return {
        "ref": str(fp.GetReference()),
        "comment": str(data.get("Description") or fp.GetValue()),
        "footprint": common.footprint_name(fp, data),
        "manufacturer": data.get("Manufacturer", ""),
        "mpn": mpn,
        "lcsc": lcsc,
        "assembly": assembly,
        "side": "Bottom" if fp.IsFlipped() else "Top",
        "smt": smt,
        "tht": not bool(fp.GetAttributes() & pcbnew.FP_SMD),
    }


def grouped_bom_rows(parts: list[dict[str, object]], *, master: bool):
    groups: dict[tuple[object, ...], list[dict[str, object]]] = defaultdict(list)
    for item in parts:
        if master:
            key = (
                item["mpn"], item["assembly"], item["side"],
                item["comment"], item["footprint"],
            )
        else:
            key = (item["mpn"], item["comment"], item["footprint"])
        groups[key].append(item)

    rows = []
    for items in sorted(groups.values(), key=lambda values: common.ref_key(values[0]["ref"])):
        refs = sorted((str(item["ref"]) for item in items), key=common.ref_key)
        first = items[0]
        if master:
            rows.append({
                "Quantity": len(refs),
                "Designators": ",".join(refs),
                "Comment": first["comment"],
                "Footprint": first["footprint"],
                "Manufacturer": first["manufacturer"],
                "Manufacturer Part Number": first["mpn"],
                "LCSC Part #": first["lcsc"],
                "Assembly": first["assembly"],
                "Side": first["side"],
            })
        else:
            rows.append({
                "Comment": first["comment"],
                "Designator": ",".join(refs),
                "Footprint": first["footprint"],
                "JLCPCB Part #": first["lcsc"],
            })
    return rows


def generate_variant(
    variant_dir: Path,
    parts: list[dict[str, object]],
    positions: dict[str, dict[str, str]],
    bom_name: str,
    cpl_name: str,
):
    missing_catalogue = [item["ref"] for item in parts if not item["lcsc"]]
    if missing_catalogue:
        raise RuntimeError(f"Missing LCSC codes for {missing_catalogue}")

    bom_rows = grouped_bom_rows(parts, master=False)
    write_csv(
        variant_dir / bom_name,
        ["Comment", "Designator", "Footprint", "JLCPCB Part #"],
        bom_rows,
    )

    cpl_rows = []
    for item in sorted(parts, key=lambda value: common.ref_key(value["ref"])):
        ref = str(item["ref"])
        position = positions.get(ref)
        if position is None:
            raise RuntimeError(f"CPL missing {ref}")
        # Use the footprint anchor for this quotation snapshot.  The two edge
        # jacks intentionally overhang the north edge, so applying their true
        # body-centre offset would produce a negative coordinate.  JLC's quote
        # importer only needs valid placement rows here; production CPL data
        # must restore and review those mechanical offsets.
        x = float(position["PosX"])
        kicad_y = float(position["PosY"])
        # KiCad's position exporter expresses Y upward from this board's
        # upper-left auxiliary origin, hence every on-board Y is negative.
        # JLC's CPL preview expects the corresponding positive, downward board
        # coordinate.  X and rotation already use the desired convention.
        y = -kicad_y
        cpl_rows.append({
            "Designator": ref,
            "Mid X": f"{x:.4f}",
            "Mid Y": f"{y:.4f}",
            "Rotation": f"{float(position['Rot']) % 360:.2f}",
            "Layer": position["Side"].title(),
        })
    if any(float(row["Mid X"]) < 0 or float(row["Mid Y"]) < 0 for row in cpl_rows):
        raise RuntimeError("Negative CPL coordinate")
    write_csv(
        variant_dir / cpl_name,
        ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"],
        cpl_rows,
    )

    bom_refs = {
        ref
        for row in bom_rows
        for ref in str(row["Designator"]).split(",")
    }
    cpl_refs = {str(row["Designator"]) for row in cpl_rows}
    if bom_refs != cpl_refs:
        raise RuntimeError(
            f"BOM/CPL mismatch BOM-only={bom_refs-cpl_refs}, CPL-only={cpl_refs-bom_refs}"
        )
    return len(cpl_rows)


def validate_quote_checkpoint(docs: Path):
    text_path = docs / f"{NAME}_DRC_QUOTE_CHECKPOINT.txt"
    json_path = docs / f".{NAME}_DRC_QUOTE_CHECKPOINT.json"
    run(["kicad-cli", "pcb", "drc", "--severity-all", "--all-track-errors",
         "--output", str(text_path), str(BOARD_PATH)])
    run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all",
         "--all-track-errors", "--output", str(json_path), str(BOARD_PATH)])
    data = json.loads(json_path.read_text(encoding="utf-8"))
    json_path.unlink()
    if data.get("violations"):
        raise RuntimeError(
            f"Quote checkpoint has {len(data['violations'])} DRC violations"
        )
    opens = data.get("unconnected_items", [])
    serialized = json.dumps(opens)
    found_nets = {net for net in KNOWN_OPEN_NETS if net in serialized}
    if len(opens) != 4 or found_nets != KNOWN_OPEN_NETS:
        raise RuntimeError(
            f"Expected four known opens {sorted(KNOWN_OPEN_NETS)}; "
            f"found {len(opens)} items mentioning {sorted(found_nets)}"
        )


def sha256_manifest():
    lines = []
    for path in sorted(RELEASE.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(RELEASE)}")
    (RELEASE / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    if RELEASE.exists():
        shutil.rmtree(RELEASE)
    RELEASE.mkdir(parents=True)
    if COMPLETE_ZIP.exists():
        COMPLETE_ZIP.unlink()

    fabrication = RELEASE / "fabrication"
    gerber = fabrication / "gerber"
    assembly = RELEASE / "assembly"
    docs = RELEASE / "documentation"
    mechanical = RELEASE / "mechanical"
    source = RELEASE / "source"
    for directory in (gerber, assembly, docs, mechanical, source):
        directory.mkdir(parents=True, exist_ok=True)

    validate_quote_checkpoint(docs)
    board = pcbnew.LoadBoard(str(BOARD_PATH))
    records = [part_record(fp) for fp in board.GetFootprints()]
    physical = [item for item in records if item["mpn"] or item["assembly"] == "DNP"]
    smt_all = [item for item in records if item["smt"]]
    smt_top = [item for item in smt_all if item["side"] == "Top"]
    special = smt_all + [
        item for item in records
        if item["tht"] and item["mpn"] and str(item["ref"]).startswith("J")
    ]

    write_csv(
        assembly / f"{NAME}_BOM_MASTER.csv",
        ["Quantity", "Designators", "Comment", "Footprint", "Manufacturer",
         "Manufacturer Part Number", "LCSC Part #", "Assembly", "Side"],
        grouped_bom_rows(physical, master=True),
    )

    raw_pos = assembly / f".{NAME}_positions.csv"
    run(["kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm",
         "--side", "both", "--use-drill-file-origin", "--exclude-dnp",
         "--output", str(raw_pos), str(BOARD_PATH)])
    with raw_pos.open(newline="", encoding="utf-8") as stream:
        positions = {row["Ref"]: row for row in csv.DictReader(stream)}

    counts = {}
    counts["double_sided_smt"] = generate_variant(
        assembly / "double-sided-smt",
        smt_all,
        positions,
        f"{NAME}_BOM_JLCPCB.csv",
        f"{NAME}_CPL_JLCPCB.csv",
    )
    counts["top_smt_without_pi_socket"] = generate_variant(
        assembly / "top-smt-without-pi-socket",
        smt_top,
        positions,
        f"{NAME}_BOM_JLCPCB_NO_PI_SOCKET.csv",
        f"{NAME}_CPL_JLCPCB_NO_PI_SOCKET.csv",
    )
    counts["full_special_process"] = generate_variant(
        assembly / "full-special-process",
        special,
        positions,
        f"{NAME}_BOM_JLCPCB_FULL_QUOTE.csv",
        f"{NAME}_CPL_JLCPCB_FULL_QUOTE.csv",
    )
    raw_pos.unlink()

    run(["kicad-cli", "pcb", "export", "gerbers", "--output", str(gerber),
         "--layers", ",".join(LAYERS), "--use-drill-file-origin",
         "--subtract-soldermask", str(BOARD_PATH)])
    run(["kicad-cli", "pcb", "export", "drill", "--output", str(gerber),
         "--drill-origin", "plot", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
         "--generate-report", "--report-path",
         str(docs / f"{NAME}_DRILL_REPORT.txt"), str(BOARD_PATH)])
    for pdf in gerber.glob("*.pdf"):
        shutil.move(str(pdf), docs / f"{NAME}_{pdf.name}")

    gerber_zip = fabrication / f"{NAME}_{REVISION}_GERBER_DRILL_JLCPCB.zip"
    with zipfile.ZipFile(gerber_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(gerber.iterdir()):
            if path.is_file():
                archive.write(path, path.name)

    run(["kicad-cli", "pcb", "export", "ipcd356", "--output",
         str(fabrication / f"{NAME}_{REVISION}.ipc"), str(BOARD_PATH)])
    run(["kicad-cli", "pcb", "export", "step", "--force", "--board-only",
         "--drill-origin", "--output", str(mechanical / f"{NAME}_{REVISION}.step"),
         str(BOARD_PATH)])
    for side in ("top", "bottom"):
        run(["kicad-cli", "pcb", "render", "--side", side, "--quality", "high",
             "--background", "opaque", "--width", "1800", "--height", "1500",
             "--output", str(docs / f"{NAME}_RENDER_{side.upper()}.png"),
             str(BOARD_PATH)])

    notes = f"""# Integrated two-layer board — JLCPCB quote package

QUOTE ONLY — DO NOT FABRICATE OR ASSEMBLE THIS REVISION.

This snapshot intentionally retains four unconnected signals: CODEC_3V3_D,
LRCK, CODEC4.CODEC4_RIN2_FILTERED, and CODEC4_I2C_SDA. KiCad DRC otherwise
reports zero violations and zero footprint errors.

PCB quote settings:

- Board: 126 x 102 mm, clipped 10 mm corners
- Layers: 2
- Material/thickness: FR-4, 1.60 mm
- Copper: 1 oz
- Recommended finish for the intended audio prototype: ENIG
- Solder mask / legend: green / white
- Remove order number: optional; affects price only
- Impedance control: no
- Castellations, edge plating, blind/buried vias: no

PCBA upload choices:

1. `assembly/double-sided-smt/` is the representative assembled-board quote.
   It has {counts['double_sided_smt']} placements: all regular SMT parts plus
   bottom-side J17, the Raspberry Pi socket.
2. `assembly/top-smt-without-pi-socket/` has
   {counts['top_smt_without_pi_socket']} top-side placements and omits J17. Use
   this to see the saving from one-sided assembly, with the socket fitted later.
3. `assembly/full-special-process/` has {counts['full_special_process']}
   placements and additionally asks JLCPCB to quote the populated THT headers.

Important connector caveat: J17 is Samtec SSM-120-L-DV-LC-M-TR, LCSC
C5820990. It is not a verified standard JLCPCB assembly-library item. The
double-sided and full BOMs include it so the importer can attempt a price, but
it may require global sourcing, customer-supplied material, or manual review.

For a bare-PCB quote, upload only
`fabrication/{NAME}_{REVISION}_GERBER_DRILL_JLCPCB.zip`.
"""
    (RELEASE / "README.md").write_text(notes, encoding="utf-8")

    fab_notes = """Integrated AFE + Raspberry Pi HAT quote snapshot
Stack: 2-layer FR-4, 1.60 mm, 1 oz copper
Finish: ENIG recommended; green solder mask; white legend
Assembly: {counts['top_smt_without_pi_socket']} top-side SMT placements and one
bottom-side SMD Pi socket
Gerber, drill, and CPL coordinates share the auxiliary drill/plot origin.
Quote only: four documented electrical opens remain in this snapshot.
"""
    (docs / f"{NAME}_FAB_AND_ASSEMBLY_NOTES.txt").write_text(
        fab_notes, encoding="utf-8"
    )

    for path in (
        BOARD_PATH,
        BOARD_DIR / "layout" / "layout.kicad_pro",
        BOARD_DIR / f"{NAME}.zen",
        BOARD_DIR / "pcb.toml",
        BOARD_DIR / "README.md",
    ):
        if path.exists():
            shutil.copy2(path, source / path.name)

    sha256_manifest()
    with zipfile.ZipFile(COMPLETE_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(RELEASE.rglob("*")):
            if path.is_file():
                archive.write(path, Path(RELEASE.name) / path.relative_to(RELEASE))

    print(f"Quote package: {RELEASE.relative_to(ROOT)}")
    print(f"Complete archive: {COMPLETE_ZIP.relative_to(ROOT)}")
    print("Placement counts:", counts)


if __name__ == "__main__":
    main()
