#!/usr/bin/env python3
"""Drop the translated native_names / unbound_natives rows this build cannot honour (the tables step and the mirror die on them).

    python tools/p3/prune_config.py BUILD_DIR       (BUILD_DIR holds gen/objects.txt)

native_names rows must name a compiled function; unbound_natives rows must name a compiled function that the decomp's markers or symbols bind
at that address. Dropped rows are appended to docs/p3/config-dropped.txt.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_port as g  # noqa: E402


def main():
    build = Path(sys.argv[1])
    objs = [l for l in (build / "gen/objects.txt").read_text().splitlines() if l.strip()]
    defined = set()
    for i in range(0, len(objs), 200):
        out = subprocess.run(["nm", "--defined-only", "-g", "-P"] + objs[i:i + 200], capture_output=True, text=True).stdout
        for line in out.splitlines():
            p = line.split()
            if len(p) >= 2 and p[1] in "TtWwDdBbRr":
                defined.add(p[0])
    decomp = ROOT / "decomp"
    syms = g.read_symbols(decomp)
    bindings = {(a, n) for n, (a, k) in syms.items() if k == "func"}
    for p in sorted((decomp / "src").rglob("*.c")):
        t = p.read_text(encoding="utf-8", errors="surrogateescape")
        for mk in g.MARKER_RE.finditer(t):
            name = g.marker_definition_name(t, mk.end())
            if name:
                bindings.add((int(mk[1], 16), name))
    dropped = []
    for fname, need_binding in (("native_names.txt", False), ("unbound_natives.txt", True)):
        path = ROOT / "config" / fname
        keep = []
        for line in path.read_text().splitlines():
            m = re.match(r"^0x([0-9A-Fa-f]{8})\s+(\S+)", line)
            if not m:
                keep.append(line)
                continue
            addr, name = int(m.group(1), 16), m.group(2)
            if name not in defined:
                dropped.append(f"{fname}\t{line.split('#')[0].strip()}\tnot a compiled function")
            elif need_binding and (addr, name) not in bindings:
                dropped.append(f"{fname}\t{line.split('#')[0].strip()}\tnot bound at that address by the decomp")
            else:
                keep.append(line)
        path.write_text("\n".join(keep) + "\n", newline="\n")
    log = ROOT / "docs/p3/config-dropped.txt"
    log.write_text("# Translated config rows this build cannot honour (tools/p3/prune_config.py): file, row, reason\n" + "\n".join(dropped) + "\n")
    print(f"dropped {len(dropped)} rows", file=sys.stderr)


if __name__ == "__main__":
    main()
