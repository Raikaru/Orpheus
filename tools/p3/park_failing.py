#!/usr/bin/env python3
"""Park the carried overrides that do not compile (the build-feedback half of tools/p3/carry_overrides.py).

    python tools/p3/park_failing.py ERRORS.json [--dry]

ERRORS.json is {unit: clang stderr} (the compile log of the mirrored units). Every error location is mapped to the carried override whose text
it falls in (the `/* Carried from Izanagi overrides/<p4addr>.c ... P3 <p3addr> ...` comment each carried file starts with, found by walking up
from the error to the nearest carried-comment or `// FUN_` marker in the mirror) and that override moves from overrides/ to
$P3_OVERRIDES_FAILED (default build/overrides-failed/) with the first error as its reason (docs/p3/override-worklist.md, section "carried but failing").
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CARRIED = re.compile(r"Carried from Izanagi overrides/([0-9a-f]{8})\.c .*?P3 ([0-9a-f]{8})")
MARKER = re.compile(r"^[ \t]*//[ \t]*FUN_[0-9A-Fa-f]{8}")


def main():
    results = json.loads(Path(sys.argv[1]).read_text())
    dry = "--dry" in sys.argv
    gen = None
    parked = {}
    for unit, err in results.items():
        for m in re.finditer(r"^(\S+?):(\d+):\d+: (?:fatal )?error: (.*)$", err, re.M):
            path, line, msg = m.group(1), int(m.group(2)), m.group(3)
            p = Path(path)
            if "/decomp/" not in path.replace("\\", "/") or not p.is_file():
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").split("\n")
            for i in range(min(line, len(lines)) - 1, -1, -1):
                c = CARRIED.search(lines[i])
                if c:
                    parked.setdefault(c.group(2), (c.group(1), msg[:100]))
                    break
                if MARKER.match(lines[i]):
                    # the mirror moves the marker below the override's own comment and helpers: look just above it
                    for j in range(i - 1, max(i - 40, -1), -1):
                        c = CARRIED.search(lines[j])
                        if c:
                            parked.setdefault(c.group(2), (c.group(1), msg[:100]))
                            break
                        if MARKER.match(lines[j]):
                            break
                    break
    for p3, (p4, why) in sorted(parked.items()):
        print(f"park {p3} (P4 {p4}): {why}")
    if dry:
        return
    out = Path(os.environ.get("P3_OVERRIDES_FAILED", ROOT / "build/overrides-failed"))
    out.mkdir(parents=True, exist_ok=True)
    notes = ROOT / "docs/p3/override-failed.tsv"
    old = notes.read_text() if notes.is_file() else ""
    rows = [old.rstrip("\n")] if old else []
    for p3, (p4, why) in sorted(parked.items()):
        src = ROOT / "overrides" / f"{p3}.c"
        if src.is_file():
            src.replace(out / f"{p3}.c")
            rows.append(f"{p4}\t{p3}\t{why}")
    notes.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"parked {len(parked)} overrides")


if __name__ == "__main__":
    main()
