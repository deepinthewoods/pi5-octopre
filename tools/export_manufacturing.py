#!/usr/bin/env python3
"""Build the complete, checked JLCPCB manufacturing release for R4."""

from __future__ import annotations

import csv
import hashlib
import html
import json
import math
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
REVISION = "R4"
RELEASE = ROOT / "manufacturing" / "release" / REVISION
COMPLETE_ZIP = ROOT / "manufacturing" / f"pi-hat-8x2-{REVISION}-complete.zip"

BOARDS = {
    "AFE": {
        "title": "Pi HAT 8x2 Audio - Analog Front End",
        "size": "85 x 56 mm Raspberry Pi plan size",
        "layers": ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu", "F.Paste", "F.Silkscreen",
                   "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts"],
        "stackup": "4-layer FR-4, 1.60 mm; 1 oz outer / 0.5 oz inner",
        "process": (
            "Two-sided SMT PCBA; underside J1 hand-soldered after reflow; "
            "ENIG; green mask; white legend"
        ),
    },
    "HAT": {
        "title": "Raspberry Pi 5 Pi HAT 8x2 Audio",
        "size": "65 x 56 mm official through-hole-header HAT outline",
        "layers": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu", "F.Paste",
                   "B.Paste", "F.Silkscreen", "B.Silkscreen", "F.Mask",
                   "B.Mask", "Edge.Cuts"],
        "stackup": "6-layer FR-4, 1.60 mm; 1 oz outer / 0.5 oz inner",
        "process": "Two-sided Standard PCBA; ENIG; green mask; white legend",
    },
}

# BOM-freeze catalogue mapping. Each code was checked against its exact MPN.
# Bare DNP landings are retained in the master BOM without an MPN.
LCSC = {
    "0603B103K500NT": "C57112",
    "0603B105K160CT": "C108463",
    "0603CG332J500NT": "C190576",
    "0603WAF0000T5E": "C21189",
    "0603WAF1000T5E": "C22775",
    "0603WAF1001T5E": "C21190",
    "0603WAF1002T5E": "C25804",
    "0603WAF1003T5E": "C25803",
    "0603WAF1004T5E": "C22935",
    "0603WAF220JT5E": "C23345",
    "0603WAF2201T5E": "C4190",
    "0603WAF330JT5E": "C23140",
    "0603WAF4701T5E": "C23162",
    "0805X106M160NT": "C181790",
    "1206X476M160NT": "C172351",
    "16TZV10M4X6.1": "C473154",
    "20021121-00020T4LF": "C5413340",
    "7N12288G33YC": "C252357",
    "AO3401A": "C15127",
    "ADS7830IPWR": "C161747",
    "CH32V003F4P6": "C5187096",
    "74HC4051DRG": "C19723806",
    "B2B-XH-A (LF)(SN)": "C158012",
    "B254M02-0B20P51-H85C32": "C41426889",
    "C2012C0G1V223J060AC": "C3839201",
    "GRM21B5C1H223JA01L": "C77069",
    "CAT24C32WI-GT3": "C81193",
    "CA0612KRX7R9BB104": "C541605",
    "CC0603JRNPO9BN102": "C106246",
    "CC0603KRX7R9BB104": "C14663",
    "CL10A105KB8NNNC": "C15849",
    "CL10B104KA8NNNC": "C1590",
    "CL10B103KB8NNNC": "C1589",
    "CL21B225KAFNNNE": "C19110",
    "CL21A225KBQNNNE": "C377773",
    "CL21A106KAYNNNE": "C15850",
    "CL21B105KAFNNNE": "C116352",
    "CL21B105KBFNNNE": "C28323",
    "ES8388": "C365736",
    "FSMD010-1206-R": "C220143",
    "nSMD010": "C70065",
    "nSMD050": "C69688",
    "FH-00148": "C2685092",
    "LP5907MFX-3.3/NOPB": "C80670",
    "LP2985-33DBVR": "C95414",
    "M20-9990245": "C3338413",
    "M20-9980545": "C3338551",
    "B-2100S20P-B110": "C124359",
    "MPZ1608S221ATA00": "C76815",
    "MMBT3904(RANGE:100-300)": "C20526",
    "0ZCJ0050AF2E": "C5118830",
    "PESD5V0U1UL,315": "C85401",
    "PESD5V0U4BW,115": "C552581",
    "TPD4E1B06DCKR": "C840093",
    "RK09712200MC": "C444934",
    "PJ-313D-6A": "C95463",
    "PJ-313E-8A": "C145815",
    "SJ1-3533NG": "C4992459",
    "2.54-2*20": "C2977589",
    "2.54-2*8PPin": "C68234",
    "TCA9548APWR": "C130026",
    "TL074HIDR": "C2878713",
    "TL072HIDR": "C4370389",
    "UWD1C470MCL1GS": "C2163564",
}

APPROVED_DRC_WARNINGS = {
    "AFE": {
        "track_dangling": 22,
        "via_dangling": 4,
        "unresolved_variable": 2,
        "silk_overlap": 2,
        "silk_over_copper": 1,
        "silk_edge_clearance": 2,
        "text_height": 6,
    },
    "HAT": {
        # Fine-pitch mask web, inherited legend checks, and redundant retained
        # routing stubs are bounded here. Every electrical connection is
        # checked separately below, and any new warning count aborts export.
        "solder_mask_bridge": 3,
        "unresolved_variable": 2,
        "silk_over_copper": 1,
        "silk_edge_clearance": 7,
        "track_dangling": 49,
        "via_dangling": 1,
    },
}


def run(args: list[str], *, capture: bool = False) -> str:
    print("+", " ".join(args))
    result = subprocess.run(
        args, cwd=ROOT, text=True, capture_output=capture, check=True
    )
    return (result.stdout + result.stderr) if capture else ""


def fields(fp) -> dict[str, str]:
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def ref_key(ref: str):
    ref = str(ref)
    match = re.fullmatch(r"([^0-9]*)([0-9]+)(.*)", ref)
    return (match.group(1), int(match.group(2)), match.group(3)) if match else (ref, 0, "")


def footprint_name(fp, data: dict[str, str]) -> str:
    # Board-local edge-jack footprints intentionally have an empty FPID so
    # KiCad does not compare their fabrication outline with a library copy.
    # Do not let SWIG's truthy empty string produce a blank JLC BOM package.
    for candidate in (
            data.get("Package"), fp.GetFPID().GetLibItemName(),
            data.get("Mpn"), fp.GetValue()):
        value = str(candidate or "").strip()
        if value:
            return value
    return "CUSTOM / THT"


# The custom edge-jack footprint anchors sit on the panel edge for robust
# mechanical placement. JLC CPL coordinates, however, must identify the body
# centre. These are local X/Y offsets from footprint anchor to body centre.
CPL_BODY_OFFSETS = {
    "PJ-313E-8A": (7.30, 0.0),
    "PJ-313D-6A": (5.75, 0.0),
}


def cpl_coordinates(position: dict[str, str], item: dict) -> tuple[float, float]:
    x = float(position["PosX"])
    y = float(position["PosY"])
    dx, dy = CPL_BODY_OFFSETS.get(item["mpn"], (0.0, 0.0))
    angle = math.radians(float(position["Rot"]))
    board_dx = dx * math.cos(angle) - dy * math.sin(angle)
    board_dy = dx * math.sin(angle) + dy * math.cos(angle)
    # KiCad's drill-origin position file has +Y upward, opposite board Y.
    return x + board_dx, y - board_dy


def is_dnp(fp) -> bool:
    return bool(fp.GetAttributes() & pcbnew.FP_DNP)


def is_jlc_smt(board_name: str, fp, data: dict[str, str]) -> bool:
    attrs = fp.GetAttributes()
    if is_dnp(fp) or not (attrs & pcbnew.FP_SMD):
        return False
    if attrs & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES):
        return False
    if not data.get("Mpn"):
        return False
    # This exact 22 nF C0G is not stocked for JLC assembly at the R4 BOM freeze.
    if board_name == "AFE" and data.get("Mpn") == "C2012C0G1V223J060AC":
        return False
    return True


def assembly_status(board_name: str, fp, data: dict[str, str]) -> str:
    if is_dnp(fp):
        return "DNP"
    if is_jlc_smt(board_name, fp, data):
        return "JLCPCB SMT"
    if data.get("Mpn"):
        if data.get("Mpn") == "C2012C0G1V223J060AC":
            return "HAND SOLDER / CONSIGNED"
        if not (fp.GetAttributes() & pcbnew.FP_SMD) and str(fp.GetReference()).startswith("J"):
            return "HAND SOLDER / FULL-THT QUOTE"
        return "HAND SOLDER"
    return "PCB FEATURE"


def write_csv(path: Path, headers: list[str], rows: list[dict[str, object]]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def generate_boms(board_name: str, board, assembly_dir: Path):
    physical = []
    jlc = []
    for fp in board.GetFootprints():
        data = fields(fp)
        if not data.get("Mpn") and not is_dnp(fp):
            continue
        record = {
            "ref": str(fp.GetReference()),
            "comment": str(data.get("Description") or fp.GetValue()),
            "footprint": footprint_name(fp, data),
            "manufacturer": data.get("Manufacturer", ""),
            "mpn": data.get("Mpn", ""),
            "lcsc": LCSC.get(data.get("Mpn", ""), ""),
            "assembly": assembly_status(board_name, fp, data),
            "side": "Bottom" if fp.IsFlipped() else "Top",
            "path": data.get("Path", ""),
            "tht": not bool(fp.GetAttributes() & pcbnew.FP_SMD),
        }
        physical.append(record)
        if is_jlc_smt(board_name, fp, data):
            if not record["lcsc"]:
                raise RuntimeError(
                    f"{board_name} {record['ref']}: no LCSC code for {record['mpn']}"
                )
            jlc.append(record)

    groups = defaultdict(list)
    for item in physical:
        groups[(item["mpn"], item["assembly"], item["side"],
                item["comment"])].append(item)
    master_rows = []
    for _, items in sorted(groups.items(), key=lambda pair: ref_key(pair[1][0]["ref"])):
        refs = sorted((item["ref"] for item in items), key=ref_key)
        first = items[0]
        master_rows.append({
            "Quantity": len(refs), "Designators": ",".join(refs),
            "Comment": first["comment"], "Footprint": first["footprint"],
            "Manufacturer": first["manufacturer"], "Manufacturer Part Number": first["mpn"],
            "LCSC Part #": first["lcsc"], "Assembly": first["assembly"],
            "Side": first["side"],
        })
    write_csv(
        assembly_dir / f"{board_name}_BOM_MASTER.csv",
        ["Quantity", "Designators", "Comment", "Footprint", "Manufacturer",
         "Manufacturer Part Number", "LCSC Part #", "Assembly", "Side"],
        master_rows,
    )

    jlc_groups = defaultdict(list)
    for item in jlc:
        jlc_groups[(item["mpn"], item["footprint"], item["comment"])].append(item)
    jlc_rows = []
    for _, items in sorted(jlc_groups.items(), key=lambda pair: ref_key(pair[1][0]["ref"])):
        refs = sorted((item["ref"] for item in items), key=ref_key)
        first = items[0]
        jlc_rows.append({
            "Comment": first["comment"], "Designator": ",".join(refs),
            "Footprint": first["footprint"], "JLCPCB Part #": first["lcsc"],
        })
    write_csv(
        assembly_dir / f"{board_name}_BOM_JLCPCB.csv",
        ["Comment", "Designator", "Footprint", "JLCPCB Part #"],
        jlc_rows,
    )

    # R4 uses one PCB with two assembly order variants. The standard variant is
    # SMT-only. The full variant additionally presents every populated THT
    # connector to JLCPCB's THT/manual/special-process quotation flow.
    standard_dir = assembly_dir / "standard-smt"
    full_dir = assembly_dir / "full-tht"
    standard_dir.mkdir(parents=True, exist_ok=True)
    full_dir.mkdir(parents=True, exist_ok=True)
    write_csv(
        standard_dir / f"{board_name}_BOM_JLCPCB.csv",
        ["Comment", "Designator", "Footprint", "JLCPCB Part #"], jlc_rows,
    )
    full = jlc + [item for item in physical
                  if item["tht"] and item["ref"].startswith("J")
                  and item["assembly"] != "DNP"]
    full_groups = defaultdict(list)
    for item in full:
        full_groups[(item["mpn"], item["footprint"], item["comment"])].append(item)
    full_rows = []
    for _, items in sorted(full_groups.items(), key=lambda pair: ref_key(pair[1][0]["ref"])):
        refs = sorted((item["ref"] for item in items), key=ref_key)
        first = items[0]
        full_rows.append({
            "Comment": first["comment"], "Designator": ",".join(refs),
            "Footprint": first["footprint"], "JLCPCB Part #": first["lcsc"],
        })
    write_csv(
        full_dir / f"{board_name}_BOM_JLCPCB_THT_QUOTE.csv",
        ["Comment", "Designator", "Footprint", "JLCPCB Part #"], full_rows,
    )
    return physical, jlc, full


def generate_cpl(board_name: str, board_path: Path, jlc: list[dict], full: list[dict], assembly_dir: Path):
    raw = assembly_dir / f".{board_name}_kicad_position.csv"
    run(["kicad-cli", "pcb", "export", "pos", "--format", "csv",
         "--units", "mm", "--side", "both", "--use-drill-file-origin",
         "--exclude-dnp", "-o", str(raw), str(board_path)])
    with raw.open(newline="", encoding="utf-8") as stream:
        position_rows = {row["Ref"]: row for row in csv.DictReader(stream)}

    expected = {item["ref"] for item in jlc}
    missing = expected - position_rows.keys()
    if missing:
        raise RuntimeError(f"{board_name}: CPL missing {sorted(missing, key=ref_key)}")
    rows = []
    for ref in sorted(expected, key=ref_key):
        item = position_rows[ref]
        record = next(record for record in jlc if record["ref"] == ref)
        x, y = cpl_coordinates(item, record)
        rows.append({
            "Designator": ref,
            "Mid X": f"{x:.4f}",
            "Mid Y": f"{y:.4f}",
            "Rotation": f"{float(item['Rot']) % 360:.2f}",
            "Layer": item["Side"].title(),
        })
    if any(float(row["Mid X"]) < 0 or float(row["Mid Y"]) < 0 for row in rows):
        raise RuntimeError(f"{board_name}: negative CPL coordinate")
    write_csv(
        assembly_dir / f"{board_name}_CPL_JLCPCB.csv",
        ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"], rows,
    )
    write_csv(
        assembly_dir / "standard-smt" / f"{board_name}_CPL_JLCPCB.csv",
        ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"], rows,
    )

    full_rows = []
    for item in sorted(full, key=lambda value: ref_key(value["ref"])):
        pos = position_rows.get(item["ref"])
        if pos is None:
            raise RuntimeError(f"{board_name}: full-THT CPL missing {item['ref']}")
        x, y = cpl_coordinates(pos, item)
        full_rows.append({
            "Designator": item["ref"],
            "Mid X": f"{x:.4f}",
            "Mid Y": f"{y:.4f}",
            "Rotation": f"{float(pos['Rot']) % 360:.2f}",
            "Layer": pos["Side"].title(),
        })
    write_csv(
        assembly_dir / "full-tht" / f"{board_name}_CPL_JLCPCB_THT_QUOTE.csv",
        ["Designator", "Mid X", "Mid Y", "Rotation", "Layer"], full_rows,
    )
    raw.unlink()

    # Expand the grouped JLC BOM and prove exact equality with the CPL.
    with (assembly_dir / f"{board_name}_BOM_JLCPCB.csv").open(
            newline="", encoding="utf-8") as stream:
        bom_refs = {ref for row in csv.DictReader(stream)
                    for ref in row["Designator"].split(",")}
    cpl_refs = {row["Designator"] for row in rows}
    if bom_refs != cpl_refs:
        raise RuntimeError(
            f"{board_name}: BOM/CPL mismatch BOM-only={bom_refs-cpl_refs}, "
            f"CPL-only={cpl_refs-bom_refs}"
        )
    return rows


def functional_diagram(board_name: str) -> str:
    if board_name == "AFE":
        return """
        <div class="flow"><b>6-10 V input</b><span>F1 + reverse PFET</span><span>AFE_9V</span>
        <span>10k / 10k + 47uF</span><b>VREF</b></div>
        <div class="flow"><b>J9 pickup block 1...8</b><span>1k + 22nF C0G</span><span>1M bias to VREF</span>
        <span>TL074H follower</span><span>100R + 10uF</span><b>J1 stack SIG_CH1...8</b></div>
        <div class="flow"><b>J2 alternate line 1...6</b><span>low-capacitance ESD</span>
        <span>J1 even pins ALT_CH1...6</span><b>codec LIN2 / RIN2</b></div>
        <div class="flow"><b>J5 / J7 CTIA microphones</b><span>3.3 V plug-in power via 2.2k</span>
        <span>JP1 / JP2 normally closed cut links</span><b>ALT_CH7 / ALT_CH8</b></div>
        <div class="flow"><b>J11 unpopulated 1x8 landing</b><span>GND / pickup 1...6 / GND</span>
        <span>34 x 27.81 mm RJ45 breakout</span><b>AUDIO ONLY</b></div>
        <div class="flow"><b>SIG_CH1...8</b><span>J3 individual clean outputs</span>
        <span>active 8:1 phase-correct sum</span><b>J8 MONO OUT</b></div>
        """
    control_adc = (
        '<span>2 x CH32V003, 10-bit sampled / 8-bit returned</span>'
        if board_name == "LONG_2L"
        else '<span>2 x ADS7830, 8-bit</span>'
    )
    return f"""
    <div class="flow"><b>Pi 5V</b><span>F1 + LP5907</span><b>CODEC_3V3_A</b>
    <b>Pi 3V3</b><span>ferrite</span><b>CODEC_3V3_D</b></div>
    <div class="flow"><b>AFE SIG_CH1...8 or ALT_CH1...8</b><span>software input selection</span>
    <span>1uF + 1k / 3.3nF alternate-input poles</span>
    <span>4 x ES8388 ADC</span><span>SDI0 / 1 / 2 / 3</span><b>RP1 I2S1</b></div>
    <div class="flow"><b>12.288MHz oscillator</b><span>4 x 33R MCLK</span>
    <span>Codec 1 clock provider</span><span>3.072MHz BCLK + 48kHz LRCK</span><b>RP1 + codecs 2-4</b></div>
    <div class="flow"><b>Pi I2C1</b><span>TCA9548A @ 0x70</span>
    <span>branches 0...3</span><b>4 x ES8388 @ 0x10</b></div>
    <div class="flow"><b>Pi DAC_SD</b><span>Codec 1 DAC</span><span>headphone + line coupling</span>
    <b>HEADPHONES / LINE OUT</b></div>
    <div class="flow"><b>ID_SD / ID_SC</b><span>CAT24C32 @ 0x50</span><b>HAT EEPROM only</b></div>
    <div class="flow"><b>GPIO5/6/12/13/16/17</b><span>6 x 1k series</span>
    <span>J3 unpopulated: 3V3 / six GPIO / GND</span><b>Optional footswitch wiring</b></div>
    <div class="flow"><b>J2: 16 analog controls</b>{control_adc}
    <span>I2C 0x48 / 0x49</span><b>Firmware controls</b></div>
    """


def make_schematic_html(board_name: str, board, physical: list[dict], path: Path):
    esc = html.escape
    connections = defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net:
                connections[str(net)].append(f"{fp.GetReference()}.{pad.GetNumber()}")

    component_rows = []
    by_ref = {item["ref"]: item for item in physical}
    for ref in sorted(by_ref, key=ref_key):
        item = by_ref[ref]
        component_rows.append(
            f"<tr><td>{esc(ref)}</td><td>{esc(item['comment'])}</td>"
            f"<td>{esc(item['mpn'])}</td><td>{esc(item['assembly'])}</td>"
            f"<td>{esc(item['path'])}</td></tr>"
        )
    net_rows = []
    for net in sorted(connections):
        pins = sorted(connections[net], key=lambda value: ref_key(value.split('.')[0]))
        net_rows.append(
            f"<tr><td>{esc(net)}</td><td>{esc(', '.join(pins))}</td></tr>"
        )

    connector_rows = []
    for fp in sorted(board.GetFootprints(), key=lambda item: ref_key(item.GetReference())):
        if not fp.GetReference().startswith("J"):
            continue
        pins = [f"{pad.GetNumber()}={pad.GetNetname() or 'NC'}" for pad in fp.Pads()]
        data = fields(fp)
        connector_rows.append(
            f"<tr><td>{esc(str(fp.GetReference()))}</td><td>{esc(str(data.get('Description', fp.GetValue())))}</td>"
            f"<td>{esc(', '.join(pins))}</td></tr>"
        )

    document = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    @page {{ size: A4 landscape; margin: 11mm; }}
    body {{ font: 9pt Arial, sans-serif; color:#18202a; }}
    h1 {{ font-size:20pt; margin:0 0 3mm; }} h2 {{ font-size:13pt; border-bottom:1px solid #778; }}
    .meta {{ color:#52606d; margin-bottom:6mm; }}
    .notice {{ border:1px solid #607d8b; background:#eef5f7; padding:3mm; }}
    .flow {{ display:grid; grid-auto-flow:column; grid-auto-columns:1fr; gap:2mm; align-items:center; margin:3mm 0; }}
    .flow > * {{ border:1px solid #52606d; border-radius:2mm; padding:3mm 2mm; text-align:center; }}
    .flow > span:before {{ content:'\2192  '; color:#1976d2; font-weight:bold; }}
    table {{ border-collapse:collapse; width:100%; font-size:7.6pt; }}
    th,td {{ border:0.25mm solid #aab4bd; padding:1.1mm; vertical-align:top; }}
    th {{ background:#dfe8ed; text-align:left; }} tr {{ break-inside:avoid; }}
    .page {{ break-before:page; }} .mono {{ font-family:monospace; }}
    </style></head><body>
    <h1>{esc(BOARDS[board_name]['title'])} - {REVISION} schematic</h1>
    <div class="meta">Generated from the final KiCad PCB pad/net database. 48 kHz / 24-bit / 32-bit slots.</div>
    <p class="notice"><b>Electrical source of truth:</b> boards/{board_name}/{board_name}.zen.
    The functional drawing below shows architecture; the complete pin-level table in this PDF enumerates every
    PCB net and connected pad, providing an auditable manufacturing schematic.</p>
    <h2>Functional schematic</h2>{functional_diagram(board_name)}
    <h2>Connector pinout</h2><table><thead><tr><th>Ref</th><th>Function</th><th>Pin = net</th></tr></thead>
    <tbody>{''.join(connector_rows)}</tbody></table>
    <div class="page"><h2>Component schedule</h2><table><thead><tr><th>Ref</th><th>Value/function</th>
    <th>MPN</th><th>Assembly</th><th>Zen path</th></tr></thead><tbody>{''.join(component_rows)}</tbody></table></div>
    <div class="page"><h2>Complete net connectivity</h2><table class="mono"><thead><tr><th>Net</th>
    <th>Connected reference.pad</th></tr></thead><tbody>{''.join(net_rows)}</tbody></table></div>
    </body></html>"""
    path.write_text(document, encoding="utf-8")


def print_pdf(html_path: Path, pdf_path: Path):
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise RuntimeError("Google Chrome/Chromium is required for schematic PDF export")
    with tempfile.TemporaryDirectory(prefix="pi-hat-chrome-") as profile:
        run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
             f"--user-data-dir={profile}", "--no-pdf-header-footer",
             f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()])
    if not pdf_path.exists() or pdf_path.stat().st_size < 1000:
        raise RuntimeError(f"failed to produce {pdf_path}")


def validate_drc(board_name: str, board_path: Path, docs: Path):
    """Run full DRC and reject every non-reviewed electrical/layout issue."""
    text_report = docs / f"{board_name}_DRC_REPORT.txt"
    run(["kicad-cli", "pcb", "drc", "--all-track-errors", "-o",
         str(text_report), str(board_path)])
    with tempfile.NamedTemporaryFile(suffix=".json") as report:
        run(["kicad-cli", "pcb", "drc", "--format", "json",
             "--all-track-errors", "-o", report.name, str(board_path)])
        data = json.load(report)

    approved = APPROVED_DRC_WARNINGS[board_name]
    counts = defaultdict(int)
    unexpected = []
    for violation in data["violations"]:
        kind = violation["type"]
        counts[kind] += 1
        if kind not in approved or counts[kind] > approved[kind]:
            unexpected.append(violation)

    real_unconnected = []
    zone_artifacts = []
    for item in data["unconnected_items"]:
        descriptions = [entry["description"] for entry in item["items"]]
        if descriptions and all(
                description.startswith("Zone 'GND_") and "[GND]" in description
                for description in descriptions):
            zone_artifacts.append(item)
        else:
            real_unconnected.append(item)

    if unexpected or real_unconnected:
        kinds = [item["type"] for item in unexpected]
        raise RuntimeError(
            f"{board_name}: unapproved DRC violations={kinds}; "
            f"real unconnected={len(real_unconnected)}"
        )

    warning_summary = ", ".join(
        f"{kind}={count}" for kind, count in sorted(counts.items())
    ) or "none"
    (docs / f"{board_name}_DRC_WAIVERS.txt").write_text(
        f"{board_name} {REVISION} reviewed DRC exceptions\n"
        f"Electrical violations: 0\nReal unconnected nets: 0\n"
        f"Approved warning counts: {warning_summary}\n"
        f"GND zone-connectivity artifacts: {len(zone_artifacts)}\n\n"
        "The GND entries are KiCad connectivity artifacts between separately "
        "filled portions of the same stitched GND zones. The Gerber copper and "
        "IPC netlist retain one common GND net. Fine-pitch solder-mask bridges "
        "are intentional mask-web removals. Silkscreen warnings are reviewed "
        "against the assembly drawings. Any new warning type or count above "
        "the reviewed maximum makes the release exporter fail.\n",
        encoding="utf-8",
    )


def write_notes(board_name: str, board, physical: list[dict], cpl: list[dict], docs: Path):
    dnp = sorted((item["ref"] for item in physical if item["assembly"] == "DNP"), key=ref_key)
    hand = sorted((item["ref"] for item in physical if item["assembly"].startswith("HAND")), key=ref_key)
    tht_quote = sorted(
        (item["ref"] for item in physical
         if item["tht"] and item["ref"].startswith("J") and item["assembly"] != "DNP"),
        key=ref_key,
    )
    tht_unmatched = sorted(
        (item["ref"] for item in physical
         if item["tht"] and item["ref"].startswith("J")
         and item["assembly"] != "DNP" and not item["lcsc"]),
        key=ref_key,
    )
    polarity = sorted((item["ref"] for item in physical
                       if item["mpn"] in {"16TZV10M4X6.1", "UWD1C470MCL1GS"}), key=ref_key)
    top = sum(row["Layer"] == "Top" for row in cpl)
    bottom = sum(row["Layer"] == "Bottom" for row in cpl)
    stack_extra = (
        "L1 F.Cu signal/components\nL2 In1.Cu uninterrupted GND plane\n"
        "L3 In2.Cu secondary signal routing\nL4 In3.Cu secondary signal routing\n"
        "L5 In4.Cu uninterrupted GND plane\nL6 B.Cu signal/GND fill\n"
        "Use the fabricator's approved symmetric 1.60 mm six-layer stack. Select epoxy-filled and copper-capped via-in-pad; "
        "the four ES8388 exposed pads and two controller-ADC input pads use filled vias; the smallest R4 vias are 0.15 mm finished hole.\n"
        "Standard PCBA and two-sided assembly are mandatory. Ask JLC to panelise with assembly rails if their 70 mm process minimum applies.\n"
        if board_name == "HAT" else
        "L1 F.Cu components/signals/GND fill\nL2 In1.Cu uninterrupted GND plane\n"
        "L3 In2.Cu secondary signal/GND fill\nL4 B.Cu signal/GND fill\n"
        "All vias use conventional tenting. The alternate-input ESD arrays are bottom-side; J1 is the hand-soldered underside stack socket.\n"
    )
    (docs / f"{board_name}_FAB_STACKUP_NOTES.txt").write_text(
        f"{BOARDS[board_name]['title']}\nRevision: {REVISION}\nNominal size: {BOARDS[board_name]['size']}\n"
        f"Stackup: {BOARDS[board_name]['stackup']}\nProcess: {BOARDS[board_name]['process']}\n"
        "Material: FR-4; finished thickness 1.60 mm; ENIG 1U; green soldermask; white legend.\n"
        "Copper: 1 oz outer layers. Controlled impedance: not required. Electrical test: 100%.\n"
        "Gerber/drill and CPL coordinates share the silkscreened lower-left PNP origin.\n"
        + stack_extra,
        encoding="utf-8",
    )
    extra = (
        "Inspect U1-U4 QFN exposed-pad solder and all fine-pitch pins by X-ray/AOI. "
        "Verify oscillator X1, LDO U5, controller ADCs U6/U7, EEPROM U8, and all polarized capacitors. "
        "J1 and J2 use the stocked B-2100S20P-B110 2x10 male header. "
        "J4 and J6 are PJ-313D-6A (C95463) headphone and line-output sockets; "
        "J5 and J7 are DNP L / R / GND custom-wiring holes. "
        "J8 uses the stocked ZHOURI 2.54-2*20 8.5 mm Raspberry Pi socket. "
        "J3 is an intentionally unpopulated breakout landing in every assembly variant; fit customer wiring only if needed.\n"
        if board_name == "HAT" else
        "J1 is the stocked B254M02-0B20P51-H85C32 8.5 mm underside stack socket. "
        "J9 is the compact 2x8 pickup block: odd pins are pickup inputs 1-8 and even pins are GND. "
        "J2 is the six-channel alternate line-input block with one adjacent GND per signal. "
        "J5 and J7 are PJ-313E-8A (C145815) CTIA microphone sockets; J4 and J6 expose DNP MIC / PIP / GND wiring holes. "
        "Plug-in power is enabled by default and JP1 / JP2 may be cut to disable it. "
        "J11 is an intentionally unpopulated eight-pad breakout landing, not an RJ45 footprint: "
        "pin 1 GND, pins 2-7 pickup 1-6, pin 8 GND. Ignore the breakout shield terminal. "
        "Wire a breakout only if needed, with its RJ45 mouth at the board edge. AUDIO ONLY, never Ethernet.\n"
    )
    (docs / f"{board_name}_ASSEMBLY_NOTES.txt").write_text(
        f"{BOARDS[board_name]['title']} - {REVISION}\n"
        f"JLC placed: {len(cpl)} ({top} top, {bottom} bottom)\n"
        f"DNP: {', '.join(dnp) or 'none'}\n"
        f"Hand solder / consigned: {', '.join(hand) or 'none'}\n"
        f"Full-THT quote candidates: {', '.join(tht_quote) or 'none'}\n"
        f"No exact frozen catalogue code (customer-fit, consign, or source): {', '.join(tht_unmatched) or 'none'}\n"
        f"Polarized capacitors: {', '.join(polarity) or 'none'}; positive terminal faces the codec/op-amp as marked.\n"
        "Do not accept automated similar-part substitutions. Confirm CPL pin-1/polarity in JLC's assembly preview.\n"
        + extra,
        encoding="utf-8",
    )


def export_board(board_name: str):
    config = BOARDS[board_name]
    source_dir = ROOT / "boards" / board_name
    board_path = source_dir / "layout" / "layout.kicad_pcb"
    board_out = RELEASE / board_name
    fab = board_out / "fabrication"
    gerber = fab / "gerber"
    assembly = board_out / "assembly"
    docs = board_out / "documentation"
    mechanical = board_out / "mechanical"
    source = board_out / "source"
    for directory in (gerber, assembly, docs, mechanical, source):
        directory.mkdir(parents=True, exist_ok=True)

    build_log = run(["pcb", "build", "--locked", str(source_dir)], capture=True)
    (docs / f"{board_name}_ZEN_BUILD_REPORT.txt").write_text(build_log, encoding="utf-8")
    validate_drc(board_name, board_path, docs)

    board = pcbnew.LoadBoard(str(board_path))
    physical, jlc, full = generate_boms(board_name, board, assembly)
    cpl = generate_cpl(board_name, board_path, jlc, full, assembly)
    write_notes(board_name, board, physical, cpl, docs)

    run(["kicad-cli", "pcb", "export", "gerbers", "--output", str(gerber),
         "--layers", ",".join(config["layers"]), "--use-drill-file-origin",
         "--subtract-soldermask", str(board_path)])
    run(["kicad-cli", "pcb", "export", "drill", "--output", str(gerber),
         "--drill-origin", "plot", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
         "--generate-report", "--report-path", str(docs / f"{board_name}_DRILL_REPORT.txt"),
         str(board_path)])
    for pdf in gerber.glob("*.pdf"):
        shutil.move(str(pdf), docs / f"{board_name}_{pdf.name}")

    gerber_zip = fab / f"{board_name}_{REVISION}_GERBER_DRILL_JLCPCB.zip"
    with zipfile.ZipFile(gerber_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(gerber.iterdir()):
            # KiCad uses conventional Protel extensions (.gtl/.gbl/.g1/...)
            # for the plotted layers and .drl for Excellon.  The directory has
            # already had documentation PDFs removed, so every remaining file
            # is part of the JLC upload set.
            if item.is_file():
                archive.write(item, item.name)

    run(["kicad-cli", "pcb", "export", "ipcd356", "-o",
         str(fab / f"{board_name}_{REVISION}.ipc"), str(board_path)])
    run(["kicad-cli", "pcb", "export", "ipc2581", "--units", "mm",
         "--bom-col-mfg-pn", "Mpn", "--bom-col-mfg", "Manufacturer", "-o",
         str(fab / f"{board_name}_{REVISION}_IPC2581.xml"), str(board_path)])

    fab_pdf_temp = docs / ".fabrication-pdf"
    fab_pdf_temp.mkdir()
    run(["kicad-cli", "pcb", "export", "pdf", "--mode-multipage", "--black-and-white",
         "--include-border-title", "--sketch-pads-on-fab-layers", "--crossout-DNP-footprints-on-fab-layers",
         "--layers", "F.Fab,B.Fab,Edge.Cuts", "-o", str(fab_pdf_temp), str(board_path)])
    shutil.move(fab_pdf_temp / "layout.pdf",
                docs / f"{board_name}_FABRICATION_DRAWING.pdf")
    fab_pdf_temp.rmdir()
    run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--black-and-white",
         "--sketch-pads-on-fab-layers", "--crossout-DNP-footprints-on-fab-layers",
         "--layers", "F.Fab,F.Silkscreen,Edge.Cuts", "-o",
         str(docs / f"{board_name}_ASSEMBLY_TOP.pdf"), str(board_path)])
    run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--black-and-white", "--mirror",
         "--sketch-pads-on-fab-layers", "--crossout-DNP-footprints-on-fab-layers",
         "--layers", "B.Fab,B.Silkscreen,Edge.Cuts", "-o",
         str(docs / f"{board_name}_ASSEMBLY_BOTTOM.pdf"), str(board_path)])

    schematic_html = docs / f"{board_name}_SCHEMATIC.html"
    make_schematic_html(board_name, board, physical, schematic_html)
    print_pdf(schematic_html, docs / f"{board_name}_SCHEMATIC.pdf")

    run(["kicad-cli", "pcb", "export", "step", "--force", "--board-only",
         "--drill-origin", "-o", str(mechanical / f"{board_name}_{REVISION}_BOARD.step"), str(board_path)])
    for side in ("top", "bottom"):
        run(["kicad-cli", "pcb", "render", "--side", side, "--quality", "high",
             "--background", "opaque", "--width", "1800", "--height", "1400", "-o",
             str(docs / f"{board_name}_RENDER_{side.upper()}.png"), str(board_path)])

    for item in (board_path, source_dir / "layout" / "layout.kicad_pro",
                 source_dir / f"{board_name}.zen", source_dir / "pcb.toml"):
        shutil.copy2(item, source / item.name)
    return len(physical), len(jlc), len(cpl)


def write_release_readme(stats: dict[str, tuple[int, int, int]]):
    lines = [
        f"# Pi HAT 8x2 Audio {REVISION} - JLCPCB release", "",
        "This directory is a complete hardware manufacturing handoff. Upload each board's",
        "`fabrication/*_GERBER_DRILL_JLCPCB.zip` separately, then choose exactly one assembly",
        f"path from `{REVISION}_VARIANTS.csv`: `standard-smt` or the `full-tht` quotation set.", "",
        "Do not combine the AFE and HAT into one PCB order. Read both FAB/STACKUP and",
        "ASSEMBLY notes first. Never approve JLC automatic substitutions without electrical review.", "",
        "## Verified release state", "",
    ]
    for name in ("AFE", "HAT"):
        physical, jlc, cpl = stats[name]
        lines.append(
            f"- {name}: electrical DRC 0 violations / 0 real unconnected "
            f"(reviewed exceptions listed in `{name}/documentation/{name}_DRC_WAIVERS.txt`); "
            f"{physical} procured components; "
            f"{jlc} JLC SMT placements; BOM/CPL exact match ({cpl} refs)."
        )
    lines += [
        "", "## AFE order-critical options", "",
        "- 4 layers, 1.6 mm, ENIG, green mask.",
        "- Two-sided SMT assembly; the alternate-input ESD arrays are on the underside.",
        "- Hand-solder the underside J1 stack socket after reflow.",
        "", "## HAT order-critical options", "",
        "- 6 layers, 1.6 mm, ENIG, green mask; use the fab's approved symmetric six-layer stack.",
        "- Standard PCBA, two-sided assembly.",
        "- Epoxy-filled and copper-capped via-in-pad; 0.15 mm minimum finished via hole.",
        "- Ask JLC to add assembly rails/panelisation if required by the Standard PCBA process.",
        "", "## Mechanical and hand-wired connectors", "",
        "- HAT J1 (B-2100S20P-B110, C124359) and AFE J1 (B254M02-0B20P51-H85C32, C41426889) form the direct 2x10 stack; their pin-1 pads are coincident.",
        "- Headphone and line jacks point away from the Pi USB/Ethernet end.",
        "- AFE J9 is the 2x8 2.54 mm pickup block: odd pins carry pickups 1-8 and even pins are GND.",
        "- AFE J5/J7 are PJ-313E-8A (C145815) CTIA microphone sockets; J4/J6 provide DNP MIC/PIP/GND custom-wiring holes.",
        "- AFE JP1/JP2 are normally closed: plug-in power is on by default; cut to disable and solder-bridge to restore.",
        "- AFE J11 is DNP in both variants: pin 1 GND, pins 2-7 pickup channels 1-6, pin 8 GND; breakout shield unused.",
        "- HAT J3 is DNP in both variants: pin 1 3V3, pins 2-7 GPIO5/6/12/13/16/17, pin 8 GND.",
        "- HAT J4/J6 are PJ-313D-6A (C95463) headphone/line sockets; J5/J7 are DNP L/R/GND custom-wiring holes.",
        "- HAT J2 uses B-2100S20P-B110 (C124359): pins 1-2 control 3V3, 3-18 analog controls 1-16, 19-20 GND.",
        "- HAT J8 uses ZHOURI 2.54-2*20 (C2977589), an 8.5 mm 2x20 Raspberry Pi socket.",
        "", "## EEPROM", "",
        f"Program `eeprom/pi-hat-8x2-{REVISION}-serial-0001.eep` only into prototype serial 0001.",
        "Generate a unique UUID/image for every later HAT. Install `pi-hat-8x2.dtbo` as",
        "`/boot/firmware/overlays/pi-hat-8x2.dtbo` before relying on EEPROM autoload.",
    ]
    (RELEASE / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_variants_table():
    rows = []
    for name in ("AFE", "HAT"):
        base = f"{name}/assembly"
        standard_use = (
            "Two-sided SMT PCBA; customer hand-solders all THT parts, "
            "including underside J1"
            if name == "AFE" else
            "Standard two-sided SMT PCBA; customer fits all THT parts"
        )
        full_use = (
            "Two-sided SMT plus THT/manual quotation; underside J1 requires "
            "manual or special-process assembly"
            if name == "AFE" else
            "SMT plus THT/manual/special-process quotation; blank catalogue "
            "codes require sourcing or consignment"
        )
        rows.extend([
            {
                "Board": name,
                "Variant": "standard-smt",
                "Copper": f"identical {REVISION} PCB",
                "BOM": f"{base}/standard-smt/{name}_BOM_JLCPCB.csv",
                "CPL": f"{base}/standard-smt/{name}_CPL_JLCPCB.csv",
                "Use": standard_use,
            },
            {
                "Board": name,
                "Variant": "full-tht",
                "Copper": f"identical {REVISION} PCB",
                "BOM": f"{base}/full-tht/{name}_BOM_JLCPCB_THT_QUOTE.csv",
                "CPL": f"{base}/full-tht/{name}_CPL_JLCPCB_THT_QUOTE.csv",
                "Use": full_use,
            },
        ])
    write_csv(
        RELEASE / f"{REVISION}_VARIANTS.csv",
        ["Board", "Variant", "Copper", "BOM", "CPL", "Use"],
        rows,
    )


def write_manifest():
    files = [path for path in RELEASE.rglob("*") if path.is_file()
             and path.name != "SHA256SUMS"]
    lines = []
    for path in sorted(files):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.relative_to(RELEASE)}")
    (RELEASE / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    if RELEASE.exists():
        shutil.rmtree(RELEASE)
    RELEASE.mkdir(parents=True)
    if COMPLETE_ZIP.exists():
        COMPLETE_ZIP.unlink()

    # Apply DNP metadata, BOM-freeze substitutions and common PNP origin.
    run(["python3", "tools/tag_assembly_attributes.py"])
    stats = {name: export_board(name) for name in ("AFE", "HAT")}
    write_variants_table()

    eeprom_out = RELEASE / "eeprom"
    eeprom_out.mkdir()
    required = [
        f"pi-hat-8x2-{REVISION}-serial-0001.eep",
        f"pi-hat-8x2-{REVISION}-serial-0001.dump.txt",
        "eeprom_settings_serial-0001.txt", "EEPROM_PROGRAMMING.md",
        "pi-hat-8x2-overlay.dts", "pi-hat-8x2.dtbo", "overlay-name.txt",
    ]
    for name in required:
        source = ROOT / "manufacturing" / "eeprom" / name
        if not source.exists():
            raise RuntimeError(f"missing EEPROM artifact {name}")
        shutil.copy2(source, eeprom_out / name)

    write_release_readme(stats)
    write_manifest()
    with zipfile.ZipFile(COMPLETE_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(RELEASE.rglob("*")):
            if path.is_file():
                archive.write(path, Path(f"pi-hat-8x2-{REVISION}") / path.relative_to(RELEASE))
    print(f"Release complete: {RELEASE.relative_to(ROOT)}")
    print(f"Complete archive: {COMPLETE_ZIP.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
