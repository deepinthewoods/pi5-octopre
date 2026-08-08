#!/usr/bin/env python3
"""Release-gate validation for the LONG_2L carrier."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "layout.kicad_pcb"
DRC_PATH = ROOT / "boards" / "LONG_2L" / "layout" / "drc_release.json"
ALLOW_UNROUTED = "--allow-unrouted" in sys.argv
EXPECTED_LINK = (
    "SIG_CH1", "GND", "SIG_CH2", "GND", "SIG_CH3", "GND",
    "SIG_CH4", "GND", "SIG_CH5", "GND", "SIG_CH6", "GND",
    "SIG_CH7", "ALT_CH7_MIC", "SIG_CH8", "ALT_CH8_MIC",
    "GND", "GND", "GND", "PI_GPIO4_AFE_POWER_ENABLE",
)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def box_mm(fp):
    box = fp.GetBoundingBox(False, False)
    return tuple(pcbnew.ToMM(value) for value in (
        box.GetX(), box.GetY(), box.GetRight(), box.GetBottom()
    ))


def intersects(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


board = pcbnew.LoadBoard(str(BOARD_PATH))
if board is None:
    raise RuntimeError(f"could not load {BOARD_PATH}")
errors = []

if board.GetCopperLayerCount() != 2:
    errors.append(f"expected 2 copper layers, found {board.GetCopperLayerCount()}")

edge = board.GetBoardEdgesBoundingBox()
width, height = pcbnew.ToMM(edge.GetWidth()), pcbnew.ToMM(edge.GetHeight())
if abs(width - 190.0) > 0.11 or abs(height - 65.0) > 0.11:
    errors.append(f"expected 190.00 x 65.00 mm outline, found {width:.3f} x {height:.3f}")

paths = {fields(fp).get("Path", fp.GetReference()): fp for fp in board.GetFootprints()}
for path, fp in paths.items():
    attrs = fp.GetAttributes()
    if attrs & pcbnew.FP_SMD and not fp.IsFlipped():
        errors.append(f"fitted SMD is not on B.Cu: {fp.GetReference()} ({path})")
    if not (attrs & pcbnew.FP_SMD) and fp.GetReference().startswith(("J", "JP")):
        if not attrs & pcbnew.FP_DNP:
            errors.append(f"manual connector is not DNP: {fp.GetReference()} ({path})")
        if not attrs & pcbnew.FP_EXCLUDE_FROM_POS_FILES:
            errors.append(f"manual connector is present in CPL: {fp.GetReference()} ({path})")
    bounds = box_mm(fp)
    if bounds[0] < 100.0 or bounds[2] > 290.0 or bounds[1] < 100.0 or bounds[3] > 165.0:
        errors.append(f"footprint protrudes beyond outline: {fp.GetReference()} {bounds}")

pi_projection = (281.2, 80.0, 337.2, 165.0)
for path, fp in paths.items():
    if path != "J_PI" and fp.IsFlipped() and intersects(box_mm(fp), pi_projection):
        errors.append(f"B-side footprint enters Pi projection: {fp.GetReference()} ({path})")

for link_path in ("J_AFE_LINK_AFE", "J_AFE_LINK_MAIN"):
    fp = paths.get(link_path)
    if fp is None:
        errors.append(f"missing {link_path}")
        continue
    pin_nets = {int(pad.GetNumber()): pad.GetNetname() for pad in fp.Pads()}
    actual = tuple(pin_nets.get(pin) for pin in range(1, 21))
    if actual != EXPECTED_LINK:
        errors.append(f"{link_path} pin map differs: {actual}")

control_adc_pins = {
    "U_CONTROL_ADC1": {
        1: "CTRL_WIPER_08", 2: "CTRL_WIPER_06", 3: "CTRL_WIPER_07",
        4: "CTRL_ADC1_RESET", 5: "CTRL_WIPER_02", 6: "CTRL_WIPER_01",
        7: "GND", 9: "CONTROL_3V3", 10: "GND", 11: "I2C_ROOT_SDA",
        12: "I2C_ROOT_SCL", 14: "CTRL_WIPER_03", 18: "CTRL_ADC1_SWIO",
        19: "CTRL_WIPER_04", 20: "CTRL_WIPER_05",
    },
    "U_CONTROL_ADC2": {
        1: "CTRL_WIPER_16", 2: "CTRL_WIPER_14", 3: "CTRL_WIPER_15",
        4: "CTRL_ADC2_RESET", 5: "CTRL_WIPER_10", 6: "CTRL_WIPER_09",
        7: "GND", 9: "CONTROL_3V3", 10: "CONTROL_3V3",
        11: "I2C_ROOT_SDA", 12: "I2C_ROOT_SCL", 14: "CTRL_WIPER_11",
        18: "CTRL_ADC2_SWIO", 19: "CTRL_WIPER_12", 20: "CTRL_WIPER_13",
    },
}
for path, expected in control_adc_pins.items():
    fp = paths.get(path)
    if fp is None:
        errors.append(f"missing {path}")
        continue
    if fields(fp).get("Mpn") != "CH32V003F4P6":
        errors.append(f"{path} is not the approved CH32V003F4P6")
    actual = {int(pad.GetNumber()): pad.GetNetname() for pad in fp.Pads()}
    mismatches = {pin: (actual.get(pin), net) for pin, net in expected.items()
                  if actual.get(pin) != net}
    if mismatches:
        errors.append(f"{path} control/address/program map differs: {mismatches}")

for path, expected_net in {
    "TP_CTRL_ADC_3V3.TP": "CONTROL_3V3",
    "TP_CTRL_ADC_GND.TP": "GND",
    "TP_CTRL_ADC1_SWIO.TP": "CTRL_ADC1_SWIO",
    "TP_CTRL_ADC2_SWIO.TP": "CTRL_ADC2_SWIO",
}.items():
    fp = paths.get(path)
    if fp is None:
        errors.append(f"missing control ADC programming pad {path}")
    elif {pad.GetNetname() for pad in fp.Pads()} != {expected_net}:
        errors.append(f"{path} is not on {expected_net}")

expected_aux = {
    "J_ALT_LINE": tuple(value for index in range(1, 7)
                        for value in (f"ALT_CH{index}", "GND")),
    "J_CODEC_LINE_OUTS": tuple(value for index in range(3, 9)
                               for value in (f"CODEC_LINE_OUT_{index}", "GND")),
}
for path, expected in expected_aux.items():
    fp = paths.get(path)
    if fp is None:
        errors.append(f"missing {path}")
        continue
    pin_nets = {int(pad.GetNumber()): pad.GetNetname() for pad in fp.Pads()}
    actual = tuple(pin_nets.get(pin) for pin in range(1, 13))
    if actual != expected:
        errors.append(f"{path} pin map differs: {actual}")

invalid_copper = []
for item in board.GetTracks():
    if isinstance(item, pcbnew.PCB_VIA):
        continue
    if item.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu):
        invalid_copper.append(item.GetLayerName())
if invalid_copper:
    errors.append(f"tracks found outside two copper layers: {sorted(set(invalid_copper))}")

subprocess.run([
    "kicad-cli", "pcb", "drc", "--format", "json", "--severity-all",
    "--all-track-errors", "--output", str(DRC_PATH), str(BOARD_PATH),
], cwd=ROOT, check=True)
drc = json.loads(DRC_PATH.read_text(encoding="utf-8"))
if drc.get("violations"):
    errors.append(f"KiCad DRC reports {len(drc['violations'])} violations")
if drc.get("unconnected_items") and not ALLOW_UNROUTED:
    errors.append(f"KiCad DRC reports {len(drc['unconnected_items'])} unconnected items")

if errors:
    raise RuntimeError("LONG_2L release validation failed:\n- " + "\n- ".join(errors))

if ALLOW_UNROUTED:
    print("LONG_2L quote-only validation passed: mechanical/placement DRC clean, "
          f"{len(drc.get('unconnected_items', []))} unrouted items explicitly allowed")
else:
    print("LONG_2L release validation passed: 190 x 65 mm, 2 layers, "
          "all fitted SMD on B.Cu, manual connectors DNP, link maps verified, "
          "zero DRC violations and zero unconnected items")
