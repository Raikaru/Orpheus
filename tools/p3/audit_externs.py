#!/usr/bin/env python3
"""Calls from the translated retail functions (overrides/*.c) whose spelling is not the shape of the function they reach.

tools/p3/mips2c_ee.py calls every callee through `extern T p3c_<addr>(...) __asm__("func_<addr>")` typed from the *retail registers*: the integer arguments first, then the
floats (a0.., f12..), the result as v0 or f0. The callee is whatever the build binds to the address: a decomp function compiled from C (spelled however the decomp spells
it), a native of src/, a P4 library function. This compares each extern with the definitions at that address (tools/p3/audit_callview.py's rules):

  ORDER  a float before an integer in the definition (the translated caller pushes the integers first)
  WIDTH  a 64-bit parameter (two stack slots) where the caller passes one word, or the other way round
  FEWER  the definition reads parameters that the retail call site does not pass
  RET    the translated caller reads a result class (eax or st(0)) that the definition does not leave

    python tools/p3/audit_externs.py --abi <build>/abi [--tsv out.tsv]
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abi_lib as L  # noqa: E402
from audit_callview import classify  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--tsv", default="")
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    ext = L.load_override_externs()
    RS = L.load_retail()
    found = collections.defaultdict(list)
    for addr, uses in ext.items():
        for d in F.defs.get(addr, ()):
            if d["file"].endswith("p3pc_tables.c") or d["variadic"] or not d["proto"]:
                continue
            for fname, ret, params in uses:
                call = {"args": [[k, k] for k in params], "res": ret, "used": 1 if ret != "v" else 0, "proto": True, "indirect": False}
                for cl in classify(call, d):
                    # a translated caller that merely returns the callee's leftover result is not evidence: RET needs retail's callee to compute a result
                    r = RS.get(addr)
                    if cl == "RET" and (r is None or r["ret"] == "v" or not set(r["rsrc"]) & set("vf")):
                        continue
                    found[(addr, d["name"], d["ukind"], cl)].append((fname, ret, params, d))
    cnt = collections.Counter(k[3] for k in found)
    print("externs: %d translated callees checked, %d findings: %s" % (len(ext), len(found), dict(cnt)))
    out = open(a.tsv, "w") if a.tsv else None
    for (addr, name, uk, cl), v in sorted(found.items(), key=lambda kv: (kv[0][3], kv[0][0])):
        fname, ret, params, d = v[0]
        s = "%-5s %08x %-32s [%s def %s:%d] called from %s (%d overrides): pushes=%s ret=%s; def=%s ret=%s" % (
            cl, addr, name, uk, F.short(d["file"]), d["line"], fname, len(v), "".join(params) or "-", ret, "".join(d["params"]) or "-", d["ret"])
        print(s)
        if out:
            out.write(s + "\n")


if __name__ == "__main__":
    main()
