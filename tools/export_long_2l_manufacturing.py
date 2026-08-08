#!/usr/bin/env python3
"""Build the checked one-sided JLCPCB release or quote package for LONG_2L."""

from __future__ import annotations

import csv
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export_manufacturing as common  # noqa: E402


NAME = "LONG_2L"
QUOTE_ONLY = "--quote-only" in sys.argv
REVISION = "R4-LONG-2L-QUOTE-R1" if QUOTE_ONLY else "R4-LONG-2L"
BOARD_PATH = ROOT / "boards" / NAME / "layout" / "layout.kicad_pcb"
RELEASE = ROOT / "manufacturing" / "release" / REVISION
COMPLETE_ZIP = ROOT / "manufacturing" / f"pi-hat-8x2-{REVISION}-complete.zip"
LAYERS = (
    "F.Cu", "B.Cu", "B.Paste", "F.Silkscreen", "B.Silkscreen",
    "F.Mask", "B.Mask", "Edge.Cuts",
)


def run(args):
    print("+", " ".join(str(value) for value in args))
    subprocess.run([str(value) for value in args], cwd=ROOT, check=True)


def write_csv(path, headers, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def make_cpl(board, jlc, assembly):
    raw = assembly / ".kicad_positions.csv"
    run([
        "kicad-cli", "pcb", "export", "pos", "--format", "csv",
        "--units", "mm", "--side", "both", "--use-drill-file-origin",
        "--exclude-dnp", "-o", raw, BOARD_PATH,
    ])
    with raw.open(newline="", encoding="utf-8") as stream:
        positions = {row["Ref"]: row for row in csv.DictReader(stream)}
    expected = {item["ref"] for item in jlc}
    if expected - positions.keys():
        raise RuntimeError(f"CPL missing {sorted(expected - positions.keys())}")
    rows = []
    for item in sorted(jlc, key=lambda value: common.ref_key(value["ref"])):
        pos = positions[item["ref"]]
        x = float(pos["PosX"])
        # The board auxiliary origin is its upper-left corner; KiCad exports
        # downward board Y as negative, while JLC expects positive downward Y.
        y = -float(pos["PosY"])
        rows.append({
            "Designator": item["ref"],
            "Mid X": f"{x:.4f}",
            "Mid Y": f"{y:.4f}",
            "Rotation": f"{float(pos['Rot']) % 360:.2f}",
            "Layer": pos["Side"].title(),
        })
    if any(row["Layer"] != "Bottom" for row in rows):
        raise RuntimeError("one-sided JLC CPL contains a non-bottom placement")
    if any(float(row["Mid X"]) < 0 or float(row["Mid Y"]) < 0 for row in rows):
        raise RuntimeError("negative JLC CPL coordinate")
    write_csv(
        assembly / f"{NAME}_CPL_JLCPCB.csv",
        ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"], rows,
    )
    with (assembly / f"{NAME}_BOM_JLCPCB.csv").open(
            newline="", encoding="utf-8") as stream:
        bom_refs = {ref for row in csv.DictReader(stream)
                    for ref in row["Designator"].split(",")}
    if bom_refs != {row["Designator"] for row in rows}:
        raise RuntimeError("JLCPCB BOM and CPL designator sets differ")
    raw.unlink()
    return rows


def make_manual_list(board, assembly):
    rows = []
    for fp in board.GetFootprints():
        attrs = fp.GetAttributes()
        if attrs & pcbnew.FP_SMD or not fp.GetReference().startswith(("J", "JP")):
            continue
        data = common.fields(fp)
        rows.append({
            "Quantity": 1,
            "Designator": fp.GetReference(),
            "Function / Path": data.get("Path", ""),
            "Comment": data.get("Description") or fp.GetValue(),
            "Footprint": common.footprint_name(fp, data),
            "Manufacturer Part Number": data.get("Mpn", ""),
            "LCSC Part #": common.LCSC.get(data.get("Mpn", ""), ""),
            "Fit": "Manual after reflow; DNP in JLC files",
        })
    rows.extend((
        {"Quantity": 1, "Designator": "ACCESSORY-A",
         "Function / Path": "Compact fold option / main board",
         "Comment": "1x20 2.54 mm male straight header", "Footprint": "Accessory",
         "Manufacturer Part Number": "", "LCSC Part #": "",
         "Fit": "Fit to J_AFE_LINK_MAIN only for stacked configuration"},
        {"Quantity": 1, "Designator": "ACCESSORY-B",
         "Function / Path": "Compact fold option / AFE",
         "Comment": "1x20 2.54 mm female straight socket", "Footprint": "Accessory",
         "Manufacturer Part Number": "", "LCSC Part #": "",
         "Fit": "Fit to J_AFE_LINK_AFE only for stacked configuration"},
        {"Quantity": 4, "Designator": "ACCESSORY-C",
         "Function / Path": "Folded-board support",
         "Comment": "M2.5 standoff, selected height to match link sockets",
         "Footprint": "Accessory", "Manufacturer Part Number": "",
         "LCSC Part #": "", "Fit": "Manual with eight M2.5 screws"},
        {"Quantity": 1, "Designator": "ACCESSORY-D",
         "Function / Path": "Cable option",
         "Comment": "Keyed straight-through 20-way female-to-female ribbon",
         "Footprint": "Accessory", "Manufacturer Part Number": "",
         "LCSC Part #": "", "Fit": "Alternative to compact fold hardware"},
    ))
    write_csv(
        assembly / f"{NAME}_MANUAL_FIT.csv",
        ["Quantity", "Designator", "Function / Path", "Comment", "Footprint",
         "Manufacturer Part Number", "LCSC Part #", "Fit"],
        sorted(rows, key=lambda row: common.ref_key(row["Designator"])),
    )


def sha_manifest():
    lines = []
    for path in sorted(RELEASE.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  "
                         f"{path.relative_to(RELEASE)}")
    (RELEASE / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    validation = [sys.executable, ROOT / "tools" / "validate_long_2l.py"]
    if QUOTE_ONLY:
        validation.append("--allow-unrouted")
    run(validation)
    if RELEASE.exists():
        shutil.rmtree(RELEASE)
    if COMPLETE_ZIP.exists():
        COMPLETE_ZIP.unlink()
    fabrication = RELEASE / "fabrication"
    gerber = fabrication / "gerber"
    assembly = RELEASE / "assembly"
    documentation = RELEASE / "documentation"
    mechanical = RELEASE / "mechanical"
    source = RELEASE / "source"
    for directory in (gerber, assembly, documentation, mechanical, source):
        directory.mkdir(parents=True, exist_ok=True)
    if QUOTE_ONLY:
        (RELEASE / "QUOTE_ONLY_DO_NOT_BUILD.txt").write_text(
            "QUOTE ONLY — DO NOT FABRICATE OR ASSEMBLE.\n"
            "This snapshot is electrically unrouted and is supplied only for pricing.\n",
            encoding="utf-8",
        )

    board = pcbnew.LoadBoard(str(BOARD_PATH))
    _physical, jlc, _full = common.generate_boms(NAME, board, assembly)
    # LONG_2L has exactly one supported PCBA configuration: bottom-side SMT.
    # The common helper also emits legacy Standard/THT quote variants; remove
    # those duplicates so the release cannot suggest that THT is assembled.
    for duplicate in (assembly / "standard-smt", assembly / "full-tht"):
        if duplicate.exists():
            shutil.rmtree(duplicate)
    cpl = make_cpl(board, jlc, assembly)
    make_manual_list(board, assembly)
    if len(cpl) != sum(1 for fp in board.GetFootprints()
                       if fp.GetAttributes() & pcbnew.FP_SMD
                       and not fp.GetAttributes() & (pcbnew.FP_DNP
                                                     | pcbnew.FP_EXCLUDE_FROM_BOM
                                                     | pcbnew.FP_EXCLUDE_FROM_POS_FILES)):
        raise RuntimeError("not every fitted SMD footprint appears in BOM/CPL")

    run(["kicad-cli", "pcb", "export", "gerbers", "--output", gerber,
         "--layers", ",".join(LAYERS), "--use-drill-file-origin",
         "--subtract-soldermask", BOARD_PATH])
    run(["kicad-cli", "pcb", "export", "drill", "--output", gerber,
         "--drill-origin", "plot", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
         "--generate-report", "--report-path", documentation / f"{NAME}_DRILL_REPORT.txt",
         BOARD_PATH])
    for pdf in gerber.glob("*.pdf"):
        shutil.move(str(pdf), documentation / f"{NAME}_{pdf.name}")
    gerber_zip = fabrication / f"{NAME}_{REVISION}_GERBER_DRILL_JLCPCB.zip"
    with zipfile.ZipFile(gerber_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(gerber.iterdir()):
            if path.is_file():
                archive.write(path, path.name)

    run(["kicad-cli", "pcb", "export", "ipc2581", "--version", "C",
         "--units", "mm", "--bom-col-mfg-pn", "Mpn", "--bom-col-mfg",
         "Manufacturer", "--bom-col-dist-pn", "LCSC Part", "--bom-col-dist",
         "LCSC", "-o", fabrication / f"{NAME}_{REVISION}.xml", BOARD_PATH])
    run(["kicad-cli", "pcb", "export", "step", "--force", "--board-only",
         "--drill-origin", "-o", mechanical / f"{NAME}_{REVISION}.step", BOARD_PATH])
    assembly_pdf_dir = documentation / ".assembly-pdf"
    run(["kicad-cli", "pcb", "export", "pdf", "--mode-multipage",
         "--layers", "F.Fab,B.Fab,F.Silkscreen,B.Silkscreen",
         "--common-layers", "Edge.Cuts", "--sketch-pads-on-fab-layers",
         "--crossout-DNP-footprints-on-fab-layers", "--black-and-white",
         "-o", assembly_pdf_dir, BOARD_PATH])
    generated_pdf = assembly_pdf_dir / "layout.pdf"
    if not generated_pdf.is_file():
        raise RuntimeError("KiCad did not create the multipage assembly drawing")
    shutil.move(str(generated_pdf), documentation / f"{NAME}_ASSEMBLY_DRAWING.pdf")
    shutil.rmtree(assembly_pdf_dir)
    for side in ("top", "bottom"):
        run(["kicad-cli", "pcb", "render", "--side", side, "--quality", "high",
             "--background", "opaque", "--width", "2400", "--height", "1200",
             "-o", documentation / f"{NAME}_RENDER_{side.upper()}.png", BOARD_PATH])

    warning = ("""\
> **QUOTE ONLY — DO NOT FABRICATE OR ASSEMBLE THIS REVISION.**
>
> This package intentionally contains an unrouted placement snapshot.  It is
> supplied only to obtain PCB/PCBA pricing and catalogue matching.  A future
> production release must pass zero-unrouted validation and will use a new
> revision identifier.

""" if QUOTE_ONLY else "")
    notes = f"""# {NAME} fabrication and assembly notes

{warning}

- Revision: {REVISION}
- Board: 190.00 x 65.00 mm, two copper layers
- FR-4: 1.60 mm; finished copper: 1 oz
- Finish / mask / legend: ENIG / green / white
- Assembly: JLCPCB Economic, one-sided bottom SMT only
- All THT connectors are DNP and excluded from the JLCPCB BOM/CPL
- Mouse-bite line: 0.60 mm NPTH perforations at x=85.00 mm from the left edge
- Snap first, then cut and inspect all twenty sacrificial copper bridges
- Do not V-score through copper; order as a single routed/perforated PCB
- The Pi socket is FH-00148, LCSC C2685092, mounted on the bottom
- The six auxiliary codec outputs are AC-coupled and intended for loads >=10 kOhm
- Fold links are pin-for-pin: never use a crossover ribbon cable
"""
    (documentation / f"{NAME}_FABRICATION_NOTES.md").write_text(notes, encoding="utf-8")
    shutil.copy2(BOARD_PATH, source / BOARD_PATH.name)
    shutil.copy2(ROOT / "boards" / NAME / "LONG_2L.zen", source / "LONG_2L.zen")
    shutil.copy2(ROOT / "boards" / NAME / "README.md", source / "README.md")
    shutil.copy2(ROOT / "boards" / NAME / "catalog_substitution_audit_2026-08-07.md",
                 documentation / "CATALOG_SUBSTITUTION_AUDIT.md")
    shutil.copytree(ROOT / "firmware" / "control-adc-ch32v003",
                    source / "firmware" / "control-adc-ch32v003")
    shutil.copy2(ROOT / "boards" / NAME / "layout" / "drc_release.json",
                 documentation / f"{NAME}_DRC.json")
    sha_manifest()
    with zipfile.ZipFile(COMPLETE_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(RELEASE.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(RELEASE.parent))
    print(f"Exported {len(cpl)} bottom-side SMT placements to {RELEASE}")
    print(f"Created {COMPLETE_ZIP}")


if __name__ == "__main__":
    main()
