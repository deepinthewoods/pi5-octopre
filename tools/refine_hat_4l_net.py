#!/usr/bin/env python3
"""Route one residual HAT net and accept it only when DRC improves."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
DSN = ROOT / "boards" / "HAT_4L" / "layout" / "hat_4l_unrouted.dsn"


def drc(path: Path, report: Path) -> dict:
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--all-track-errors",
         "--severity-all", "--format", "json", "-o", str(report),
         str(path)],
        check=False,
        stdout=subprocess.DEVNULL,
    )
    return json.loads(report.read_text())


def net_open_count(report: dict, net: str) -> int:
    marker = f"[{net}]"
    return sum(
        any(marker in item["description"] for item in connection["items"])
        for connection in report["unconnected_items"]
    )


parser = argparse.ArgumentParser()
parser.add_argument("net")
parser.add_argument("--java", type=Path, required=True)
parser.add_argument("--jar", type=Path, required=True)
parser.add_argument("--passes", type=int, default=40)
parser.add_argument(
    "--all-signal-layers",
    action="store_true",
    help="allow a short residual route on In1.Cu as a last-resort crossover",
)
parser.add_argument(
    "--rip-target",
    action="store_true",
    help="replace the selected net's complete existing route",
)
args = parser.parse_args()

with tempfile.TemporaryDirectory(prefix="hat-net-refine-") as temporary:
    work = Path(temporary)
    before = drc(BOARD, work / "before.json")
    before_net = net_open_count(before, args.net)
    if before_net == 0:
        print(f"{args.net}: already connected")
        raise SystemExit(0)

    prepare_command = [
        "python3", str(ROOT / "tools" / "prepare_hat_4l_route.py"),
        f"--only-net={args.net}",
    ]
    if args.all_signal_layers:
        prepare_command.append("--all-signal-layers")
    if args.rip_target:
        prepare_command.append("--rip-targets")
    subprocess.run(
        prepare_command,
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    route_dsn = work / "route.dsn"
    route_ses = work / "route.ses"
    shutil.copy2(DSN, route_dsn)
    subprocess.run(
        [str(args.java), "-Xmx4g", "-jar", str(args.jar),
         "--gui.enabled=false", f"--user_data_path={work / 'user'}",
         "--logging.file.enabled=false", "--logging.console.level=ERROR",
         f"--router.max_passes={args.passes}",
         "--router.optimizer.enabled=false",
         "-da", "-de", str(route_dsn), "-do", str(route_ses),
         "-mt", "1"],
        check=True,
    )

    candidate_dir = work / "project"
    candidate_dir.mkdir()
    candidate = candidate_dir / "layout.kicad_pcb"
    shutil.copy2(BOARD, candidate)
    shutil.copy2(BOARD.with_suffix(".kicad_pro"),
                 candidate.with_suffix(".kicad_pro"))
    fp_table = BOARD.parent / "fp-lib-table"
    if fp_table.exists():
        shutil.copy2(fp_table, candidate_dir / "fp-lib-table")
    if args.rip_target:
        candidate_board = pcbnew.LoadBoard(str(candidate))
        for item in list(candidate_board.GetTracks()):
            if item.GetNetname() == args.net:
                candidate_board.Delete(item)
        pcbnew.SaveBoard(str(candidate), candidate_board)
    # Normally retain existing trunks: the refinement session only adds the
    # missing branch. With --rip-target the candidate is cleared first and the
    # session supplies a complete replacement for the selected net.
    subprocess.run(
        ["python3", str(ROOT / "tools" / "import_freerouting_session.py"),
         str(candidate), str(route_ses), "--only", args.net],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    after = drc(candidate, work / "after.json")
    after_net = net_open_count(after, args.net)
    ignored_types = {"lib_footprint_issues"}
    before_violations = sum(
        violation["type"] not in ignored_types for violation in before["violations"]
    )
    after_violations = sum(
        violation["type"] not in ignored_types for violation in after["violations"]
    )
    if after_net < before_net and after_violations <= before_violations:
        shutil.copy2(candidate, BOARD)
        print(
            f"{args.net}: accepted {before_net} -> {after_net} open pairs; "
            f"DRC {before_violations} -> {after_violations}"
        )
    else:
        safe_name = args.net.replace("/", "_").replace(".", "_")
        failed_board = BOARD.parent / f"refine_failed_{safe_name}.kicad_pcb"
        failed_report = BOARD.parent / f"refine_failed_{safe_name}.json"
        failed_session = BOARD.parent / f"refine_failed_{safe_name}.ses"
        shutil.copy2(candidate, failed_board)
        shutil.copy2(work / "after.json", failed_report)
        shutil.copy2(route_ses, failed_session)
        kinds = {}
        for violation in after["violations"]:
            kinds[violation["type"]] = kinds.get(violation["type"], 0) + 1
        raise RuntimeError(
            f"{args.net}: rejected route; opens {before_net} -> {after_net}, "
            f"DRC {before_violations} -> {after_violations} {kinds}; "
            f"saved {failed_board.name}"
        )
