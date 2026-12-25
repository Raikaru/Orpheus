#!/usr/bin/env python3
"""Ghidra-style `u64` parameters in the decomp's declarations of functions the port implements as natives (docs/p3/M3-REPORT.md).

The decomp declares some retail functions as `u32 FUN_005136f8(u64 param_1, u32 param_2);` (Ghidra's register view: an EE register is 64 bits). On the i386 host a `u64`
argument takes two stack slots, so the native `func_005136f8(int32_t socket, int32_t *status)` read the high half of the first argument as its second one (status was NULL, the
card check said "No memory card"). This lists every such declaration whose address has a native in src/ or overrides/; each is a `config/mirror_fixes_late.txt` row.

    python tools/p3/u64_decl_audit.py
"""
import glob
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import engine  # noqa: E402


def main():
    natives = {}
    for p in engine.files(engine.source_roots(ROOT), "*.c") + glob.glob(str(ROOT / "overrides/*.c")):
        t = engine.read(p, ROOT, errors="replace")
        for m in re.finditer(r"^[A-Za-z_][\w \t\*]*?\b(func_([0-9a-f]{8}))\s*\(([^)]*)\)\s*\{", t, re.M):
            natives[m.group(2)] = (m.group(3).strip(), Path(p).relative_to(ROOT).as_posix())
    hits = {}
    for p in glob.glob(str(ROOT / "decomp/src/**/*.c"), recursive=True) + glob.glob(str(ROOT / "decomp/include/**/*.h"), recursive=True):
        t = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"^[^\n(){};]*?\b(?:FUN|func)_([0-9a-fA-F]{8})\s*\(([^)]*\bu64\b[^)]*)\)\s*;", t, re.M):
            a = m.group(1).lower()
            if a in natives:
                hits.setdefault(a, []).append((Path(p).relative_to(ROOT).as_posix(), m.group(0).strip()))
    for a, v in sorted(hits.items()):
        print("%s native(%s) %s" % (a, natives[a][0][:70], natives[a][1]))
        for p, s in v[:3]:
            print("    %s: %s" % (p, s[:110]))
    print(len(hits), "declarations of natives with a u64 parameter")


if __name__ == "__main__":
    main()
