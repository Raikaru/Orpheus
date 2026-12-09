#!/usr/bin/env python3
"""Second literal pass for the platform layer: `0x00xxxxxx` Persona 4 retail addresses that tools/p3/retarget.py left because its address map only
carried function starts and `twin-ref` data. tools/p3/data/datamap2.tsv (data and function pointers the identical twin functions reference, aligned
instruction by instruction) maps more of them, with its vote counts.

A literal is rewritten only when it is a P4 address with a conflict-free datamap2 row and is not itself a Persona 3 address of any map (a value that is
both is ambiguous: the first pass may already have rewritten it); everything else is listed and left.

    python tools/p3/retarget_literals2.py [--write] DIR_OR_FILE...
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retarget  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
LIT = re.compile(r"(?<![A-Za-z0-9_])0x00([0-9a-fA-F]{6})([uU]?)(?![0-9A-Fa-fxX_])")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args()
    code, data = retarget.load_map()
    m2 = {}
    for line in (DATA / "datamap2.tsv").read_text().splitlines():
        if line.startswith("#") or not line:
            continue
        f = line.split("\t")
        if int(f[3]) == 0:
            m2[int(f[0], 16)] = int(f[1], 16)
    p3_values = set(code.values()) | set(data.values()) | set(m2.values())
    done, ambiguous, left = {}, set(), set()
    files = []
    for p in map(Path, a.paths):
        files += sorted(q for q in p.rglob("*") if q.suffix in (".c", ".h", ".inc")) if p.is_dir() else [p]
    for p in files:
        text = p.read_text(encoding="utf-8", errors="surrogateescape")

        def sub(m):
            v = int("00" + m.group(1), 16)
            if not 0x100000 <= v < 0x938A00:
                return m.group(0)
            if v in m2:
                if v in p3_values and m2[v] != v:
                    ambiguous.add(m.group(0))
                    return m.group(0)
                done[v] = m2[v]
                return "0x%08X%s" % (m2[v], m.group(2))
            left.add(m.group(0))
            return m.group(0)

        new = LIT.sub(sub, text)
        if new != text:
            print(f"{p}: {sum(1 for _ in LIT.finditer(text)) } literals scanned, rewritten", file=sys.stderr)
            if a.write:
                p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
    print(f"retarget_literals2: {len(done)} distinct values mapped, {len(ambiguous)} ambiguous (left), {len(left)} unmapped (left)", file=sys.stderr)
    for v in sorted(ambiguous):
        print("ambiguous", v, file=sys.stderr)


if __name__ == "__main__":
    main()
