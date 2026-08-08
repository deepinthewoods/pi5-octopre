#!/usr/bin/env python3
"""DRC-gate Freerouting results one net at a time.

The input board is never modified until a candidate both reduces that net's
ratsnest count and has no real KiCad DRC violations.  This is intentionally
conservative: old Freerouting releases can find useful paths on this dense
board, but their internal clearance model is not authoritative.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')
IGNORED_DRC = {"lib_footprint_issues"}


def parse_sexpr(text: str):
    tokens = TOKEN.findall(text)
    index = 0

    def parse_one():
        nonlocal index
        token = tokens[index]
        index += 1
        if token != "(":
            return token[1:-1] if token.startswith('"') else token
        result = []
        while tokens[index] != ")":
            result.append(parse_one())
        index += 1
        return result

    return parse_one()


def child(form, name):
    return next(item for item in form[1:]
                if isinstance(item, list) and item and item[0] == name)


def is_protected(form) -> bool:
    return any(isinstance(item, list) and item[:2] == ["type", "protect"]
               for item in form)


def routed_nets(session: Path) -> list[str]:
    root = parse_sexpr(session.read_text(encoding="utf-8"))
    network = child(child(root, "routes"), "network_out")
    result = []
    for form in network[1:]:
        if not isinstance(form, list) or not form or form[0] != "net":
            continue
        if form[1] == "GND":
            continue
        if any(isinstance(item, list) and item and item[0] in {"wire", "via"}
               and not is_protected(item) for item in form[2:]):
            result.append(form[1])
    return result


def run_drc(board: Path, report: Path) -> dict:
    completed = subprocess.run(
        ["kicad-cli", "pcb", "drc", "--all-track-errors", "--severity-all",
         "--format", "json", "-o", str(report), str(board)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=False,
    )
    if not report.exists():
        raise RuntimeError(f"KiCad DRC failed ({completed.returncode}) for {board}")
    return json.loads(report.read_text(encoding="utf-8"))


def real_violations(report: dict) -> int:
    return sum(v["type"] not in IGNORED_DRC for v in report["violations"])


def net_opens(report: dict, net: str) -> int:
    marker = f"[{net}]"
    return sum(any(marker in item.get("description", "")
                   for item in connection.get("items", []))
               for connection in report["unconnected_items"])


def copy_project(source: Path, target: Path) -> None:
    shutil.copy2(source, target)
    project = source.with_suffix(".kicad_pro")
    if not project.exists():
        # Checkpoints intentionally keep descriptive PCB filenames but share
        # the active layout project's fabrication rules.
        project = source.parent / "layout.kicad_pro"
    if project.exists():
        shutil.copy2(project, target.with_suffix(".kicad_pro"))
    fp_table = source.parent / "fp-lib-table"
    if (fp_table.exists()
            and fp_table.resolve() != (target.parent / "fp-lib-table").resolve()):
        shutil.copy2(fp_table, target.parent / "fp-lib-table")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("board", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    source = args.board.resolve()
    session = args.session.resolve()
    output = (args.output or source).resolve()
    nets = routed_nets(session)
    print(f"Evaluating {len(nets)} routed nets from {session.name}")

    with tempfile.TemporaryDirectory(prefix="salvage-fr-") as temp_name:
        temp = Path(temp_name)
        working = temp / "working.kicad_pcb"
        copy_project(source, working)
        baseline = run_drc(working, temp / "baseline.json")
        if real_violations(baseline):
            raise RuntimeError("source board has real DRC violations")

        accepted: list[tuple[str, int, int]] = []
        for index, net in enumerate(nets, 1):
            before = run_drc(working, temp / "before.json")
            before_opens = net_opens(before, net)
            candidate = temp / "candidate.kicad_pcb"
            copy_project(working, candidate)
            # Keep the source net's existing copper.  A refine DSN can contain
            # both locked/protected trunks and newly routed branches; deleting
            # the trunk would turn a useful branch into dozens of opens.
            imported = subprocess.run(
                ["python3", str(ROOT / "tools" / "import_freerouting_session.py"),
                 str(candidate), str(session), "--only", net],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            if imported.returncode:
                print(f"[{index}/{len(nets)}] reject {net}: import failed")
                continue
            after = run_drc(candidate, temp / "after.json")
            after_opens = net_opens(after, net)
            errors = real_violations(after)
            if errors == 0 and after_opens < before_opens:
                shutil.copy2(candidate, working)
                accepted.append((net, before_opens, after_opens))
                print(f"[{index}/{len(nets)}] accept {net}: "
                      f"{before_opens} -> {after_opens} opens")
            else:
                print(f"[{index}/{len(nets)}] reject {net}: "
                      f"{before_opens} -> {after_opens} opens, {errors} DRC")

        copy_project(working, output)
        final = run_drc(output, temp / "final.json")
        print(f"Accepted {len(accepted)} nets; final total opens "
              f"{len(final['unconnected_items'])}, real DRC "
              f"{real_violations(final)}")
        for net, before_count, after_count in accepted:
            print(f"  {net}: {before_count} -> {after_count}")


if __name__ == "__main__":
    main()
