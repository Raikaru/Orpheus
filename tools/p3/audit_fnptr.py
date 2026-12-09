#!/usr/bin/env python3
"""Calls through function-pointer tables whose spelling is not the shape of the functions the table holds (the classes: `void` callbacks that retail returns from, a call
without the instance argument in `a0`, argument order, u64, result class).

A table (an array of structs of function pointers, `gEffRingKinds[kind].advance(object)`; or an array of plain pointers) is filled by initialisers and read by calls. The
decomp declares the slots K&R (`int (*)()`, nothing is checked) or typed, and spells the call by how it thinks about the slot; on MIPS a callback finds its arguments in `a0..`
whatever the spelling. This pairs every indirect call of the mirror with the functions that the initialisers put in the same slot (the same struct type and field index, or
the same table variable), and compares the call's view (what it pushes, whether it reads the result) with each function's definition as tools/p3/audit_callview.py does.

    python tools/p3/audit_fnptr.py --abi <build>/abi [--class FEWER,RET,...] [--tsv out.tsv]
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
    ap.add_argument("--class", dest="cls", default="")
    ap.add_argument("--tsv", default="")
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    want = set(a.cls.split(",")) if a.cls else None
    by_name = collections.defaultdict(list)
    for d in F.fns:
        if d["def"] and d["ukind"] != "p4rw" and not d["file"].endswith("p3pc_tables.c"):
            by_name[d["name"]].append(d)
    slot_targets = collections.defaultdict(set)     # (struct, field index) -> function names
    var_targets = collections.defaultdict(set)      # table variable -> function names
    for x in F.inits:
        if x["stype"] and len(x["path"]) >= 1:
            slot_targets[(x["stype"], x["path"][-1])].add(x["fn"])
        var_targets[x["var"]].add(x["fn"])
    words = L.load_fnptr_words()
    vars_by_elem = collections.defaultdict(set)
    for v in F.vars:
        if v.get("elem"):
            vars_by_elem[v["elem"]].add(v["name"])
    found = collections.defaultdict(list)
    ncalls = 0
    for c in F.calls:
        if not c["indirect"] or not c["ckey"] or c["ukind"] != "mirror":
            continue
        st, idx, field, var, off, ssz = c["ckey"][:6]
        binit = c["ckey"][6] if len(c["ckey"]) > 6 else None
        if binit and (var not in F.syms or F.syms[var][1]):
            var = binit          # a local pointer initialised from a global table: the table
        targets = []          # (function name or None, address or None)
        if st and idx >= 0:
            targets += [(n, None) for n in slot_targets.get((st, idx), set())]
            cand = {var} if var in F.syms and not F.syms[var][1] else vars_by_elem.get(st, set())
        else:
            targets += [(n, None) for n in var_targets.get(var, set())]
            cand = {var}
        for v in cand:
            if v not in F.syms or F.syms[v][1]:
                continue
            addr0 = F.syms[v][0]
            size = L.SYM_SIZE.get(v, 0)
            if size <= 0:      # no size in the symbol list (`extern MdlDispatch13 table[];`): up to the next data symbol
                above = [a2 for n2, (a2, f2) in F.syms.items() if not f2 and a2 > addr0]
                size = (min(above) - addr0) if above else 0
                size = min(size, 0x1000)
            stride = ssz if st and idx >= 0 and ssz > 0 else 4
            if size <= 0 or stride <= 0:
                continue
            for j in range(size // stride):
                w = words.get(addr0 + j * stride + (off if st and idx >= 0 and off >= 0 else 0))
                if w is not None:
                    targets.append((None, w))
        if not targets:
            continue
        ncalls += 1
        seen_t = set()
        for n, w in targets:
            ds = by_name.get(n, ()) if n else F.defs.get(w, ())
            for d in ds:
                if (d["file"], d["line"]) in seen_t:
                    continue
                seen_t.add((d["file"], d["line"]))
                for cl in classify(c, d):
                    if want is None or cl in want:
                        found[(cl, st or var, field, d["name"], d["file"], d["line"])].append(c)
    cnt = collections.Counter(k[0] for k in found)
    print("fnptr: %d table calls checked, %d (class, slot, function) findings: %s" % (ncalls, len(found), dict(cnt)))
    out = open(a.tsv, "w") if a.tsv else None
    for (cl, tab, field, n, f, line), calls in sorted(found.items()):
        c = calls[0]
        d = next(x for x in F.fns if x["name"] == n and x["file"] == f and x["line"] == line and x["def"])
        a_ = d.get("a")
        s = "%-5s %s.%s -> %s%s [%s:%d] def=%s ret=%s | %d call(s) eg %s:%d in %s pushed=%s res=%s used=%s" % (
            cl, tab, field, n, " (%08x)" % a_ if a_ is not None else "", F.short(f), line, "".join(d["params"]) or "-", d["ret"], len(calls), F.short(c["file"]), c["line"], c["in"],
            "".join(x[0] for x in c["args"]) or "-", c["res"], c["used"])
        print(s)
        if out:
            out.write(s + "\n")


if __name__ == "__main__":
    main()
