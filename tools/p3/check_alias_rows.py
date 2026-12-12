#!/usr/bin/env python3
"""Alias rows (the 64-bit build, docs/p3/bug-classes.md "the host-pointer / guest-word seam"): a linker alias and the function it jumps to have the same register classes.

tools/gen_port.py tables binds a name no object defines to a function: `RwCameraBeginUpdate` (Persona 3's decomp calls it, the mirror cut its body) jumps to the P4 RenderWare
library's `p4rw_RwCameraBeginUpdate`, `cvFs_open_image_and_add_volume` to the port's `func_0053b318`, a `func_003e1030` name to the compiled retail function. A direct call
through the alias is adapted to the row of the alias's *name* in gen/obj64w/abi.json (obj64l on Linux x86-64) (tools/port64/gptr_rewrite.py adapt_call), so that row has to be the row of the function it
reaches; when the two differ a pointer reaches a callee that takes a guest word or the reverse, and the first run faults far from the cause. This reads the generated table and
the ABI table and lists every alias whose classes (result, then each parameter: pointer / integer / float) differ from its target's.

    check_alias_rows.py --tables gen/p3pc_tables64.c --abi gen/obj64w/abi.json [--ledger config/alias_row_ledger.tsv] [--strict]

Accepted differences go in the ledger (`alias<TAB>reason`). Exit status 1 when a new one is found."""
import argparse
import json
import re
import sys

THUNK = re.compile(r'__asm__\(".text\\n\.globl (\w+)\\n\.def \w+\\n\.scl 2\\n\.type 32\\n\.endef\\n\w+:\\n\\tjmp (\w+)\\n"\);')
# the ELF x86-64 form (Linux x86-64: gen_port.py thunk(): an optional `.hidden`, `.globl`, `.type name,@function`, `jmp target@PLT`); the AArch64 form (`b target`) is not read
THUNK_ELF64 = re.compile(r'__asm__\("(?:\.hidden \w+\\n)?\.globl (\w+)\\n\.type \1,@function\\n\1:\\n\\tjmp (\w+)(?:@PLT)?\\n"\);')


def classes(row):
    if row is None or row.get("skip") or any(p is None for p in row["params"]):
        return None
    return (row["ret"], tuple(p["cls"] for p in row["params"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tables", required=True)
    ap.add_argument("--abi", required=True)
    ap.add_argument("--ledger")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--stamp")
    a = ap.parse_args()
    with open(a.abi, encoding="utf-8") as stream:
        table = json.load(stream)
    with open(a.tables, encoding="utf-8") as stream:
        text = stream.read()
    ledger = {}
    if a.ledger:
        try:
            for ln in open(a.ledger, encoding="utf-8"):
                if ln.strip() and not ln.startswith("#"):
                    f = ln.rstrip("\n").split("\t")
                    ledger[f[0]] = f[1] if len(f) > 1 else ""
        except FileNotFoundError:
            pass
    found, used, n = [], set(), 0
    for name, target in THUNK.findall(text) + THUNK_ELF64.findall(text):
        n += 1
        x, y = table.get(name), table.get(target)
        cx, cy = classes(x), classes(y)
        if x is None and cy is not None and name not in ledger:
            # an alias with no row: a call through it is not adapted (the declaration the caller wrote decides what it passes)
            found.append((name, target, ("-", ("no row",)), cy))
            continue
        if cx is None or cy is None:
            continue
        # the parameters the alias's row has beyond the target's are not compared (a K&R `()` row against a typed one is the thunk rule's: resolve_thunks)
        m = min(len(cx[1]), len(cy[1]))
        if cx[0] != cy[0] and None not in (cx[0], cy[0]) or cx[1][:m] != cy[1][:m] or (len(cx[1]) != len(cy[1]) and m and False):
            if name in ledger:
                used.add(name)
            else:
                found.append((name, target, cx, cy))
    for name, target, cx, cy in sorted(found):
        print(f"alias {name} -> {target}: the alias's row is {cx[0]} ({', '.join(cx[1])}), the target's {cy[0]} ({', '.join(cy[1])})")
    print(f"check_alias_rows: {n} aliases, {len(found)} with another row than their target, {len(used)} accepted in the ledger", file=sys.stderr)
    if a.strict:
        for k in sorted(set(ledger) - used):
            print(f"alias_rows: stale ledger row {k}")
    if not found and a.stamp:
        with open(a.stamp, "w", encoding="utf-8") as stream:
            stream.write(f"{n} aliases\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
