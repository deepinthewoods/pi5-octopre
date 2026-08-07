#!/usr/bin/env python3
"""Build the separate R4 cost (four-layer HAT / two-layer AFE) release."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pcbnew

import export_manufacturing as premium


ROOT = Path(__file__).resolve().parents[1]
REVISION = "R4-COST-4L2L"
RELEASE = ROOT / "manufacturing" / "release" / REVISION
COMPLETE_ZIP = ROOT / "manufacturing" / "pi-hat-8x2-R4-cost-4L2L-complete.zip"
BOARDS = {
    "AFE_2L": {
        "kind": "AFE",
        "layers": ["F.Cu", "B.Cu", "F.Paste", "F.Silkscreen",
                   "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts"],
        "stack": "2-layer FR-4, 1.60 mm, 1 oz outer copper",
    },
    "HAT_4L": {
        "kind": "HAT",
        "layers": ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu", "F.Paste",
                   "B.Paste", "F.Silkscreen", "B.Silkscreen", "F.Mask",
                   "B.Mask", "Edge.Cuts"],
        "stack": "4-layer FR-4, 1.60 mm, 1 oz outer / 0.5 oz inner",
    },
}


def run(args: list[str], *, capture: bool = False) -> str:
    print("+", " ".join(args))
    result = subprocess.run(
        args, cwd=ROOT, text=True, capture_output=capture, check=True
    )
    return (result.stdout + result.stderr) if capture else ""


def validate_clean_drc(name: str, board_path: Path, docs: Path):
    text_path = docs / f"{name}_DRC_REPORT.txt"
    json_path = docs / f".{name}_DRC_REPORT.json"
    run(["kicad-cli", "pcb", "drc", "--all-track-errors", "-o",
         str(text_path), str(board_path)])
    run(["kicad-cli", "pcb", "drc", "--format", "json",
         "--all-track-errors", "-o", str(json_path), str(board_path)])
    data = json.loads(json_path.read_text(encoding="utf-8"))
    json_path.unlink()
    if data["violations"] or data["unconnected_items"]:
        raise RuntimeError(
            f"{name}: release requires zero DRC violations and zero "
            f"unconnected items; found {len(data['violations'])} / "
            f"{len(data['unconnected_items'])}"
        )


def export_board(name: str):
    config = BOARDS[name]
    kind = config["kind"]
    source_dir = ROOT / "boards" / name
    board_path = source_dir / "layout" / "layout.kicad_pcb"
    output = RELEASE / name
    fab = output / "fabrication"
    gerber = fab / "gerber"
    assembly = output / "assembly"
    docs = output / "documentation"
    mechanical = output / "mechanical"
    source = output / "source"
    for directory in (gerber, assembly, docs, mechanical, source):
        directory.mkdir(parents=True, exist_ok=True)

    build_log = run(["pcb", "build", "--locked", str(source_dir)], capture=True)
    (docs / f"{name}_ZEN_BUILD_REPORT.txt").write_text(
        build_log, encoding="utf-8"
    )
    validate_clean_drc(name, board_path, docs)

    board = pcbnew.LoadBoard(str(board_path))
    physical, jlc, full = premium.generate_boms(kind, board, assembly)
    premium.generate_cpl(kind, board_path, jlc, full, assembly)

    run(["kicad-cli", "pcb", "export", "gerbers", "--output", str(gerber),
         "--layers", ",".join(config["layers"]), "--use-drill-file-origin",
         "--subtract-soldermask", str(board_path)])
    run(["kicad-cli", "pcb", "export", "drill", "--output", str(gerber),
         "--drill-origin", "plot", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
         "--generate-report", "--report-path",
         str(docs / f"{name}_DRILL_REPORT.txt"), str(board_path)])
    for pdf in gerber.glob("*.pdf"):
        shutil.move(str(pdf), docs / f"{name}_{pdf.name}")

    gerber_zip = fab / f"{name}_{REVISION}_GERBER_DRILL_JLCPCB.zip"
    with zipfile.ZipFile(gerber_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(gerber.iterdir()):
            if item.is_file():
                archive.write(item, item.name)

    run(["kicad-cli", "pcb", "export", "ipcd356", "-o",
         str(fab / f"{name}_{REVISION}.ipc"), str(board_path)])
    run(["kicad-cli", "pcb", "export", "ipc2581", "--units", "mm",
         "--bom-col-mfg-pn", "Mpn", "--bom-col-mfg", "Manufacturer", "-o",
         str(fab / f"{name}_{REVISION}_IPC2581.xml"), str(board_path)])
    run(["kicad-cli", "pcb", "export", "step", "--force", "--board-only",
         "--drill-origin", "-o", str(mechanical / f"{name}_{REVISION}.step"),
         str(board_path)])
    for side in ("top", "bottom"):
        run(["kicad-cli", "pcb", "render", "--side", side, "--quality", "high",
             "--background", "opaque", "--width", "1800", "--height", "1400",
             "-o", str(docs / f"{name}_RENDER_{side.upper()}.png"),
             str(board_path)])

    notes = [
        f"Pi HAT 8x2 Audio {name} — {REVISION}",
        f"Stack: {config['stack']}",
        "Finish: ENIG; green solder mask; white legend; 100% electrical test.",
        "Gerber, drill, IPC, and CPL coordinates use the board drill/plot origin.",
    ]
    if name == "HAT_4L":
        notes += [
            "In1.Cu is a near-continuous GND reference plane; only a grouped "
            "four-line slow-control crossing and a 2.31 mm LRCK bypass use it.",
            "In2.Cu is secondary signal routing with ground-rich fill.",
            "Use ordinary mechanically drilled through vias; no blind/buried vias.",
        ]
    else:
        notes += [
            "Both outer layers use broad stitched GND fill; there is no internal plane.",
            "Prototype noise and EMC performance before volume manufacture.",
        ]
    (docs / f"{name}_FAB_STACKUP_NOTES.txt").write_text(
        "\n".join(notes) + "\n", encoding="utf-8"
    )

    for item in (board_path, source_dir / "layout" / "layout.kicad_pro",
                 source_dir / f"{name}.zen", source_dir / "pcb.toml",
                 source_dir / "README.md"):
        if item.exists():
            shutil.copy2(item, source / item.name)
    return len(physical), len(jlc)


def write_manifest():
    lines = []
    for path in sorted(RELEASE.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(RELEASE)}")
    (RELEASE / "SHA256SUMS").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def main():
    if RELEASE.exists():
        shutil.rmtree(RELEASE)
    RELEASE.mkdir(parents=True)
    if COMPLETE_ZIP.exists():
        COMPLETE_ZIP.unlink()

    stats = {name: export_board(name) for name in BOARDS}
    shutil.copy2(ROOT / "manufacturing" / "R4_COST_4L2L.md",
                 RELEASE / "DESIGN_AND_VALIDATION_NOTES.md")
    lines = [
        f"# Pi HAT 8x2 Audio {REVISION}", "",
        "Separate cost-edition manufacturing release. Do not combine these files",
        "with the premium R4-6L4L Gerber or drill archives.", "",
        "Both boards passed zero-violation, zero-unconnected KiCad DRC at export.",
        "The BOM is electrically unchanged from premium R4; CPL files are generated",
        "from these cost layouts' actual component placements.", "",
    ]
    for name, (physical, jlc) in stats.items():
        lines.append(f"- {name}: {physical} procured parts; {jlc} JLC SMT placements")
    (RELEASE / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_manifest()

    with zipfile.ZipFile(COMPLETE_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(RELEASE.rglob("*")):
            if path.is_file():
                archive.write(path, Path(REVISION) / path.relative_to(RELEASE))
    print(f"Release complete: {RELEASE.relative_to(ROOT)}")
    print(f"Complete archive: {COMPLETE_ZIP.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
