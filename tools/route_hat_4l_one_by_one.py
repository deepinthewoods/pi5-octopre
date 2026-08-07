#!/usr/bin/env python3
"""Route unresolved non-wiper HAT nets individually and retain clean wins."""

from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
DSN = ROOT / "boards" / "HAT_4L" / "layout" / "hat_4l_unrouted.dsn"
REPORT = ROOT / "boards" / "HAT_4L" / "layout" / "drc_one_by_one.rpt"
SESSION = ROOT / "boards" / "HAT_4L" / "layout" / "hat_4l_one_net.ses"
ROUTER = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/tmp/freerouting.l7svXa/freerouting-2.2.4-linux-x64/bin/freerouting"
)


def run(command, timeout=None):
    return subprocess.run(
        [str(item) for item in command], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=timeout, check=True,
    ).stdout


def drc():
    run(("kicad-cli", "pcb", "drc", "--output", REPORT, BOARD))
    text = REPORT.read_text()
    violations = int(re.search(r"Found (\d+) DRC violations", text).group(1))
    unconnected = int(re.search(r"Found (\d+) unconnected pads", text).group(1))
    return violations, unconnected, text


def unresolved_nets(text):
    result = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("[unconnected_items]"):
            continue
        block = lines[index + 1:index + 5]
        if any("Zone 'GND_" in entry for entry in block):
            continue
        match = next((re.search(r"\[([^]]+)]", entry) for entry in block
                      if re.search(r"\[([^]]+)]", entry)), None)
        if match is None:
            continue
        net = match.group(1)
        if net.startswith("CTRL_WIPER_") or net in {"GND", "CONTROL_3V3"}:
            continue
        if net not in result:
            result.append(net)
    return result


violations, unconnected, report_text = drc()
if violations:
    raise RuntimeError(f"one-by-one router requires zero violations, found {violations}")

targets = unresolved_nets(report_text)
print(f"Evaluating {len(targets)} unresolved non-wiper nets")
accepted = 0
for target in targets:
    before = unconnected
    try:
        run((sys.executable, "tools/prepare_hat_4l_route.py",
             f"--only-net={target}"), timeout=60)
        router_output = run((
            ROUTER, "-de", DSN.relative_to(ROOT),
            "-do", SESSION.relative_to(ROOT),
            "--gui.enabled=false", "--router.max_passes=4",
            "--user_data_path=/tmp/freerouting.l7svXa/user_hat_one_by_one",
        ), timeout=60)
    except subprocess.TimeoutExpired:
        print(f"Timed out {target}")
        continue
    if not re.search(r"final score:.*\(0 unrouted\)", router_output):
        print(f"No complete route for {target}")
        continue

    run((sys.executable, "tools/import_freerouting_session.py",
         BOARD, SESSION, *[f"CTRL_WIPER_{index:02d}" for index in range(1, 17)]))
    run((sys.executable, "tools/finish_hat_4l.py"))
    new_violations, new_unconnected, _ = drc()
    if new_violations == 0 and new_unconnected < before:
        accepted += 1
        unconnected = new_unconnected
        print(f"Accepted {target}: {before} -> {new_unconnected} unconnected")
        continue

    print(
        f"Rejected {target}: {new_violations} violations, "
        f"{new_unconnected} unconnected"
    )
    run((sys.executable, "tools/reset_hat_4l_to_preroutes.py"))
    run((sys.executable, "tools/finish_hat_4l.py"))
    violations, unconnected, _ = drc()
    if violations or unconnected != before:
        raise RuntimeError(
            f"rollback after {target} produced {violations} violations and "
            f"{unconnected} unconnected (expected {before})"
        )

print(f"Accepted {accepted} individually routed nets; {unconnected} records remain")
