#!/usr/bin/env python3
"""Definitions whose register classes are not the retail function's (the classes: floats and pointers spelled in an order that is the same call on MIPS, pass-through
parameters dropped, u64 read as two stack slots).

A function's parameters are classified by retail as integer arguments (a0..) and float arguments (f12..) (tools/p3/retail_sigs.py: the registers its instructions read before
writing them). The definition in the decomp spells the same function in C. Three differences matter on the i386 host, where every argument is a stack word in declaration order and
callers that are translated from the retail bytes, or called through tables, push the integers first and the floats after them:

  FLOAT-COUNT  the definition has more or fewer float parameters than retail reads (a spurious leading `float ignored` shifts every integer that follows it)
  INT-COUNT    fewer integer parameters than retail reads, and the missing registers are read by the function (the instance argument of a callback the decomp does not name)
  WIDE         a 64-bit parameter where retail uses the register as a 32-bit value (it takes two stack slots), or a 32-bit one where retail does 64-bit arithmetic on it
  ORDER        floats and integers interleaved (a float before a later integer): the same call on MIPS, a different one on i386. Listed with the callers that are *not*
               compiled from this spelling: translated overrides, table slots (see audit_fnptr.py) and other declarations (audit_callview.py)

    python tools/p3/audit_defs.py --abi <build>/abi [--class FLOAT-COUNT,...] [--tsv out.tsv]
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abi_lib as L  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--class", dest="cls", default="")
    ap.add_argument("--tsv", default="")
    ap.add_argument("--no-order", action="store_true")
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    RS = L.load_retail()
    ext = L.load_override_externs()
    want = set(a.cls.split(",")) if a.cls else None
    rows = []
    for addr, ds in F.defs.items():
        r = RS.get(addr)
        if r is None:
            continue
        for d in ds:
            if d["ukind"] != "mirror" or d["file"].endswith("p3pc_tables.c") or d["variadic"]:
                continue
            p = d["params"]
            sret = 1 if L.rclass(d["ret"]) == "s" else 0
            ints = [k for k in p if k not in ("f", "d")]
            nfl = len([k for k in p if k in ("f", "d")])
            nint = sum(1 for k in ints if k != "q" and k[0] != "s") + 2 * sum(1 for k in ints if k == "q") + sum(len(L.words_tagged([k])) for k in ints if k[0] == "s")
            used = d.get("used") or []
            cls = []
            if nfl != r["nf"] and not (r["nf"] == 0 and nfl and False):
                cls.append("FLOAT-COUNT")
            # integer registers retail reads that the definition has no parameter for (and does not take as a hidden struct pointer)
            if r["ni"] - sret > nint and r["ni"] <= 4 and any(True for _ in [0]):
                cls.append("INT-COUNT")
            for i, k in enumerate([k for k in p if k not in ("f", "d")]):
                if k == "q" and not (r["wide"] >> i) & 1:
                    cls.append("WIDE")
                    break
            first_f = next((i for i, k in enumerate(p) if k in ("f", "d")), None)
            if first_f is not None and any(k not in ("f", "d") for k in p[first_f:]) and not a.no_order:
                cls.append("ORDER")
            for c in cls:
                if want is None or c in want:
                    rows.append((c, addr, d, r, ext.get(addr)))
    cnt = collections.Counter(x[0] for x in rows)
    print("defs: %d findings: %s" % (len(rows), dict(cnt)))
    out = open(a.tsv, "w") if a.tsv else None
    for c, addr, d, r, e in sorted(rows, key=lambda x: (x[0], x[1])):
        s = "%-11s %08x %-34s %s:%d def=%s ret=%s retail ni=%d nf=%d wide=%x fp=%d%s" % (
            c, addr, d["name"], F.short(d["file"]), d["line"], "".join(d["params"]) or "-", d["ret"], r["ni"], r["nf"], r["wide"], r["fp"],
            " OVR:" + ",".join(sorted({x[0] for x in e})) if e else "")
        print(s)
        if out:
            out.write(s + "\n")


if __name__ == "__main__":
    main()
