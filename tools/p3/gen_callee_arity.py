#!/usr/bin/env python3
"""Writes tools/p3/data/callee_arity.tsv: for every retail function that C defines (the decomp's typed code or a port native, not a generated translation) the number and
classes of its parameters as the compiler read them (the merged ABI facts of an x64 or mirror build: `<build>/gen/obj64w/abi_merged.json`).

tools/p3/mips2c_ee.py reads it to give every translated call at least as many arguments as the callee's prototype takes (a retail caller that leaves an argument in the
register it already holds, or in the outgoing stack slot, passes it; counting only the registers the caller sets up before the call dropped them: 0x00532420, 0x005365b8)
and tools/p3/check_translation_arity.py checks the generated overrides against it. Rows of functions the spec translates (`func` / `sig`) are left out: their declaration is the
spec's. Addresses and numbers only.

    python tools/p3/gen_callee_arity.py --abi <build>/gen/obj64w/abi_merged.json [--out tools/p3/data/callee_arity.tsv]
    python tools/p3/gen_callee_arity.py --update-owned [--add-missing] --abi <build>/gen/obj64w/abi.json --bindings <build>/gen/p4rw/p4rw_bindings.tsv

The second form edits the existing tables in place for the addresses Izanagi's RenderWare clean layer owns (the `O` rows of the build's p4rw_bindings.tsv): the layer's definition is
the callee there, and the final ABI table (`abi.json`, which p4rw_abi.py gave every spelling of the address the layer's row) has its classes, while `abi_merged.json` has the row of
whatever C definition the mirror stripped or the override that is no longer spliced. tools/p3/rwclean_seam_abi.py (the `stale` check) compares the tables with the layer.
Only rows that exist are corrected and the float list completed; `--add-missing` also gives the addresses without a row the layer's classes. That changes what the translator
declares (a parameter it passes on to a pointer parameter becomes a pointer: regenerating overrides/ with the full table rewrites the own signatures of six generated overrides,
`func_00490050(void *)`), so the committed tables are the corrected ones and the generated overrides are unchanged (`tools/p3/regen_ee_overrides.py` leaves no diff).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CLS = {"ptr": "p", "int": "i", "float": "f"}


def update_owned(abi, a):
    owned = set()
    for line in Path(a.bindings).read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) == 2 and f[0] == "O":
            owned.add(f[1].lower())
    arity_path = Path(a.out)
    head, rows = [], {}
    for ln in arity_path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("#"):
            head.append(ln)
        elif ln.strip():
            ad, cls = ln.split("\t")
            rows[ad] = cls
    float_path = arity_path.with_name("callee_float_ret.tsv")
    fhead, floats = [], []
    for ln in float_path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("#"):
            fhead.append(ln)
        elif ln.strip():
            floats.append(ln.strip())
    floats = set(floats)
    changed = []
    for ad in sorted(owned):
        r = abi.get("func_" + ad)
        if r is None or r.get("skip"):
            continue
        cls = ""
        if r.get("params") is not None and not any(p is None for p in r["params"]):
            cls = "".join(CLS.get(p["cls"], "i") for p in r["params"])
        if cls:
            if ad not in rows and not a.add_missing:
                pass
            elif rows.get(ad) != cls:
                changed.append(f"{ad} arity {rows.get(ad)} -> {cls}")
                rows[ad] = cls
        elif ad in rows:
            changed.append(f"{ad} arity {rows[ad]} -> (none)")
            del rows[ad]
        isf = r.get("ret") == "float"
        if isf != (ad in floats):
            changed.append(f"{ad} float result {ad in floats} -> {isf}")
            floats.add(ad) if isf else floats.discard(ad)
    with open(arity_path, "w", newline="\n") as f:
        f.write("\n".join(head) + "\n")
        for ad in sorted(rows):
            f.write(f"{ad}\t{rows[ad]}\n")
    with open(float_path, "w", newline="\n") as f:
        f.write("\n".join(fhead) + "\n")
        for ad in sorted(floats):
            f.write(ad + "\n")
    print(f"gen_callee_arity: {len(owned)} owned addresses, {len(changed)} rows changed")
    for c in changed:
        print("  " + c)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--out", default=str(ROOT / "tools" / "p3" / "data" / "callee_arity.tsv"))
    ap.add_argument("--update-owned", action="store_true", help="edit the rows of the layer's addresses in place from the final ABI table (needs --bindings)")
    ap.add_argument("--bindings", default="", help="<build>/gen/p4rw/p4rw_bindings.tsv: its `O` rows are the layer's addresses")
    ap.add_argument("--add-missing", action="store_true", help="with --update-owned: also add the rows the layer's addresses do not have (changes regenerated overrides)")
    a = ap.parse_args()
    abi = json.load(open(a.abi))
    if a.update_owned:
        return update_owned(abi, a)
    spec_rows = set()
    for spec in sorted((ROOT / "tools" / "mips2c").glob("p3_*.spec")):
        for ln in spec.read_text().splitlines():
            m = re.match(r"(?:func|sig)\s+([0-9a-fA-F]{8})\b", ln)
            if m:
                spec_rows.add(m.group(1).lower())
    gen = set()
    for f in (ROOT / "overrides").glob("*.c"):
        if "Generated by tools/p3/mips2c_ee.py" in f.read_text(encoding="utf-8", errors="replace")[:400]:
            gen.add(f.stem)
    rows = []
    for name, r in sorted(abi.items()):
        m = re.fullmatch(r"func_([0-9a-f]{8})", name)
        if not m or m.group(1) in spec_rows or m.group(1) in gen:
            continue
        if r.get("params") is None or any(p is None for p in r["params"]):
            continue      # a variadic function: no fixed arity to hold a call to
        cls = "".join(CLS.get(p["cls"], "i") for p in r["params"])
        if not cls:
            continue
        rows.append((m.group(1), cls))
    # every function (C-defined or translated) whose result is a float: a translated caller that ignores the result must still declare it `float`, or on i386 the callee's
    # `fld` leaves one x87 stack slot per call and the ninth call finds the stack full (docs/p3/bug-classes.md, "translation-x87-leak")
    fl = sorted(m.group(1) for name, r in abi.items() for m in [re.fullmatch(r"func_([0-9a-f]{8})", name)] if m and r.get("ret") == "float")
    with open(str(Path(a.out).with_name("callee_float_ret.tsv")), "w", newline="\n") as f:
        f.write("# Addresses of the functions whose result is a float (the ABI facts of an x64 build, tools/p3/gen_callee_arity.py). Read by tools/p3/mips2c_ee.py and" + chr(10))
        f.write("# tools/p3/check_translation_arity.py. Addresses only." + chr(10))
        for addr in fl:
            f.write(addr + chr(10))
    print(f"gen_callee_arity: {len(fl)} float-returning functions")
    with open(a.out, "w", newline="\n") as f:
        f.write("# Parameter classes (i integer or guest word, p pointer, f float) of the functions C defines (decomp or port), from the ABI facts of an x64 build:\n")
        f.write("# tools/p3/gen_callee_arity.py. Read by tools/p3/mips2c_ee.py and tools/p3/check_translation_arity.py. Addresses and numbers only.\n")
        for addr, cls in rows:
            f.write(f"{addr}\t{cls}\n")
    print(f"gen_callee_arity: {len(rows)} functions")


if __name__ == "__main__":
    sys.exit(main())
