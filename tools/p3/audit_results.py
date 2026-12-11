#!/usr/bin/env python3
"""Functions the decomp defines `void` (or with a narrower result) that retail returns a value from (the classes: `void` callbacks that retail returns from, result-class
mismatches).

A MIPS function that ends with `move v0, x` (or a callee's result still in `$v0`) returns it whatever the C says; callers and callback tables read `$v0`. On i386 a `void`
function leaves `eax` as the code last happened to use it: a caller that reads it gets garbage (`btlTargetCreateCommandCostPacket` ended with `work->action = action`, so every battle
action packet pointer was the action: the first skill corrupted it). tools/p3/retail_sigs.py records, for each retail function, the class of its result, where the value comes
from at each return (rsrc: c = the last call's result handed on, v/f = written by this function, n = never written) and how many retail callers read it (rv/rf). This lists the
mirror's `void` definitions of functions that retail returns from:

  READ-V   some retail caller reads $v0 (rv > 0) and the result is computed here (rsrc has v/f): the caller gets garbage on the host
  READ-C   a retail caller reads it, the value is a callee's result handed on: eax carries it by accident on i386 (a void function that ends with a call), fragile
  CALLBACK-V / CALLBACK-C  the function is a callback (a word of the retail data, a table or a lui/addiu pair holds its address) and it computes an integer
           result / hands a callee's result on; the callers are indirect, so no retail caller shows the read (the callers are in C: audit_fnptr.py resolves the slot when
           the table is a global; a callback table reached through a local pointer, `callbacks[0](record)`, is what these two classes are for)
  CALLBACK a float callback whose `$f0` is probably a leftover
  PASSIVE  everything else (the leftover of an ordinary void function): not listed unless --all

    python tools/p3/audit_results.py --abi <build>/abi [--all] [--tsv out.tsv]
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
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--tsv", default="")
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    RS = L.load_retail()
    rows = []
    for addr, ds in F.defs.items():
        r = RS.get(addr)
        if not r or r["ret"] == "v":
            continue
        for d in ds:
            if d["ukind"] != "mirror" or d["file"].endswith("p3pc_tables.c") or L.rclass(d["ret"]) != "v":
                continue
            comp = bool(set(r["rsrc"]) & set("vf"))
            if (r["rv"] or r["rf"]) and comp:
                cls = "READ-V"
            elif r["rv"] or r["rf"]:
                cls = "READ-C"
            elif r["fp"] and r["ret"] == "i" and "v" in r["rsrc"]:
                cls = "CALLBACK-V"      # a table or pointer holds it and it computes an integer result
            elif r["fp"] and r["ret"] == "i" and "c" in r["rsrc"]:
                cls = "CALLBACK-C"      # ... or hands a callee's result on (`return inner(...)` that the decomp spells as a call statement): the record creators of the effect tables
            elif r["fp"] and comp:
                cls = "CALLBACK"
            else:
                cls = "PASSIVE"
            rows.append((cls, addr, d, r))
    cnt = collections.Counter(x[0] for x in rows)
    print("results: %d void definitions that retail returns from: %s" % (len(rows), dict(cnt)))
    out = open(a.tsv, "w") if a.tsv else None
    for cls, addr, d, r in sorted(rows, key=lambda x: (x[0], x[1])):
        if cls == "PASSIVE" and not a.all:
            continue
        s = "%-8s %08x %-32s %s:%d ret=%s rsrc=%s rv=%d rf=%d nc=%d fp=%d" % (cls, addr, d["name"], F.short(d["file"]), d["line"], r["ret"], r["rsrc"], r["rv"], r["rf"], r["nc"], r["fp"])
        print(s)
        if out:
            out.write(s + "\n")


if __name__ == "__main__":
    main()
