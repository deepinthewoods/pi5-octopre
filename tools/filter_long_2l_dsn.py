#!/usr/bin/env python3
"""Keep only selected connection nets in a LONG_2L Specctra DSN.

All components, pads, keepouts, and protected existing wires remain in the
file.  Removing unrelated ``network/net`` forms lets Freerouting solve small
functional batches without trading one completed area against another.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


if len(sys.argv) < 4:
    raise SystemExit("usage: filter_long_2l_dsn.py INPUT.dsn OUTPUT.dsn NET ...")

source = Path(sys.argv[1])
target = Path(sys.argv[2])
keep = frozenset(sys.argv[3:])
lines = source.read_text(encoding="utf-8").splitlines(keepends=True)

result = []
index = 0
removed = 0
pattern = re.compile(r'^    \(net (?:"([^"]+)"|([^\s()]+))')
while index < len(lines):
    match = pattern.match(lines[index])
    if not match:
        result.append(lines[index])
        index += 1
        continue
    name = match.group(1) or match.group(2)
    block = []
    depth = 0
    while index < len(lines):
        line = lines[index]
        block.append(line)
        depth += line.count("(") - line.count(")")
        index += 1
        if depth == 0:
            break
    if name in keep:
        result.extend(block)
    else:
        # Retain the net identity so its protected existing copper remains a
        # real obstacle, but give it no pins for this routing batch.
        result.append(re.sub(r"\(pins[^)]*\)", "(pins)", "".join(block)))
        removed += 1

missing = keep - {
    (match.group(1) or match.group(2))
    for line in lines
    if (match := pattern.match(line))
}
if missing:
    raise RuntimeError(f"requested DSN nets not found: {sorted(missing)}")
target.write_text("".join(result), encoding="utf-8")
print(f"Kept {len(keep)} active nets and depopulated {removed} nets in {target}")
