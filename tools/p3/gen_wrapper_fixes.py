#!/usr/bin/env python3
"""Mirror-fix rows for the re4 forwarding wrappers whose parameter types are the generator's guess (docs/p3/bug-classes.md, "re4 wrapper shapes").

The decomp's re4 CRI files spell dozens of `lock; inner(a, b, c); unlock` wrappers with one shape, `(ADXT adxt, void (*func)(), void *obj)`, whatever the inner function
takes: an integer pattern id, a file name, a data pointer. On the i386 host the three are one word each and nothing notices. On the 64-bit host the parameter that is typed as a
function pointer is converted with p4_fn_g2h (a guest data address, such as the AFS table of a voice, becomes a tagged non-pointer that the inner function dereferences), and a
`void *` that carries an integer is a host pointer built from it. A wrapper takes what its inner function takes: this tool reads the inner function's row in the merged ABI
table and writes the rows that give the wrapper those types.

    gen_wrapper_fixes.py --decomp DECOMP --abi gen/obj64w/abi_merged.json [--check ROWS]    prints rows `unit<TAB>old<TAB>new<TAB>reason<TAB>1`
"""
import argparse
import json
import re
from pathlib import Path

WRAP = re.compile(
    r"(?P<head>(?:void|Sint32|Uint32|int|u32|s32)\s+(?P<name>\w+)\((?P<p0>[A-Za-z_ ]+?\s*\w+), void \(\*func\)\(\), void \*obj\))\s*\{\s*"
    r"\w+\(\);\s*(?:return\s+)?(?P<inner>\w+)\(\w+, func, obj\);\s*(?:\w+\(\);\s*)?(?:return \w+;\s*)?\}", re.S)
CTYPE = {"ptr": "void *", "int": "Sint32"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--abi", required=True)
    a = ap.parse_args()
    table = json.loads(Path(a.abi).read_text(encoding="utf-8"))
    reason = ("a forwarding wrapper takes what its inner function takes: the decomp's re4 generator typed every `lock; inner(a, b, c); unlock` as (ADXT, void (*)(), void *), "
              "and on the 64-bit host the middle parameter is converted as a code address and an integer `void *` as a host pointer (tools/p3/gen_wrapper_fixes.py)")
    n = 0
    for path in sorted((Path(a.decomp) / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        for m in WRAP.finditer(text):
            inner = table.get(m["inner"])
            if inner is None or inner.get("skip") or len(inner["params"]) < 3 or any(p is None for p in inner["params"][:3]):
                continue
            cls = [p["cls"] for p in inner["params"][:3]]
            if any(c not in CTYPE for c in cls):
                continue
            want = [("ADXT adxt" if cls[0] == "ptr" else "Sint32 adxt"), ("void *func" if cls[1] == "ptr" else "Sint32 func"), ("void *obj" if cls[2] == "ptr" else "Sint32 obj")]
            if cls == ["ptr", "ptr", "ptr"] and m["p0"].strip().startswith("ADXT"):
                if True:       # (the shape already is the right classes except the function pointer: `void *func` is what the inner function takes)
                    pass
            new = m["head"].replace("void (*func)()", want[1]).replace("void *obj", want[2], 1) if False else \
                f"{m['head'].split(m['name'] + '(')[0]}{m['name']}({m['p0'] if cls[0] == 'ptr' else 'Sint32 adxt'}, {want[1]}, {want[2]})"
            if new == m["head"]:
                continue
            unit = path.relative_to(Path(a.decomp)).as_posix()
            print("\t".join((unit, m["head"], new, reason, "1")))
            n += 1
    import sys
    print(f"gen_wrapper_fixes: {n} rows", file=sys.stderr)


if __name__ == "__main__":
    main()
