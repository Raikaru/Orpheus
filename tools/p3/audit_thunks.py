#!/usr/bin/env python3
"""Retail pass-through thunks that the decomp's C compiles with fewer parameters than they forward (the class of row 79 of docs/p3/M3-REPORT.md, bug-classes.md 5 and 11).

A retail thunk is `[lw a0, off(a0) | move a0, ...]; j callee` (or the same with a frame and `jal callee; ... jr ra`): it writes at most a0 and leaves every other argument
register as its caller set it, so the callee reads whatever the caller passed. The decomp spells the thunk with the parameters Ghidra saw (`void f(void) { g(); }`,
`T f(S *x) { return g(x->member); }`); on i386 the arguments the thunk does not declare are not on the stack, and the callee reads garbage (the ADXT file name of row 79).

This tool lists every thunk, with the retail evidence, and the number of arguments it must take and forward:

    effective arity = the highest integer argument register that the callee reads (tools/p3/data/retail_sigs.tsv `ni`, through chains of thunks) and the thunk does not
                      define itself; float arguments (`nf`) are listed but not forwarded by the rule (their order against the integers is the callee's prototype's)

    python tools/p3/audit_thunks.py --abi <build>/abi --stripped <build>/gen/stripped_functions.tsv --elf SLUS_216.21 [--tsv out.tsv] [--rules out.tsv]

`--rules` writes config/p3_thunk_arity.tsv rows (`address <TAB> arity <TAB> a0 <TAB> callee`; addresses and numbers only) which `forward_retail_thunks` (tools/p3_views.py)
reads: the mirror pass rewrites the C definition of each thunk listed there to take `arity` integer parameters (the decomp's own typed ones keep their types) and
forward them all to the callee.
"""
import argparse
import glob
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abi_lib as L  # noqa: E402


def thunk_shape(M, fn):
    """None, or (callee address, a0 origin) for a body that only forwards: any frame instructions, at most one definition of a0 (a load or move from a0 itself, or a
    constant), no other argument register or float register written before the call, then `j callee` or `jal callee` followed by the return."""
    ins = [i for i in fn.ins if i.mn != "nop"]
    if not ins or len(ins) > 14:
        return None
    ARG = set(range(4, 12))
    written = set()
    callee = None
    tail = False
    a0 = "kept"
    for k, i in enumerate(ins):
        m = i.mn
        if m in ("j", "jal"):
            callee = i.tgt
            tail = m == "j"
            # the delay slot instruction runs before the callee: it may define an argument
            rest = ins[k + 1:k + 2]
            for d in rest:
                gd, gu, fd, fu = M.regs(d)
                for r in gd & ARG:
                    written.add(r)
                    if r == 4:
                        a0 = "defined"
            after = ins[k + 2:]
            if tail:
                if after:
                    return None
            else:
                # jal ...; the result is returned: only frame teardown and `jr ra` may follow
                for d in after:
                    if d.mn not in ("jr", "ld", "lw", "addiu", "daddiu", "lq"):
                        return None
            break
        if m in ("jr", "jalr", "beq", "bne", "beql", "bnel", "blez", "bgtz", "bltz", "bgez", "blezl", "bgtzl", "bltzl", "bgezl", "b", "bal", "syscall", "break"):
            return None
        if m in ("sd", "sq", "sw", "sh", "sb", "swc1"):
            # a store of ra / saved registers into the frame is fine; anything else is real work
            if i.rs != 29:
                return None
            continue
        gd, gu, fd, fu = M.regs(i)
        if fd:
            return None
        for r in gd:
            if r in ARG:
                written.add(r)
                if r == 4:
                    a0 = "load" if (m in M.LOADS and i.rs == 4) else "move" if m in ("daddu", "addu", "or") and (i.rs == 4 or i.rt == 4) else "defined"
                    if m in M.LOADS and i.rs != 4:
                        a0 = "defined"
    if callee is None:
        return None
    return callee, a0, written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--stripped", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--tsv", default="")
    ap.add_argument("--rules", default="")
    ap.add_argument("--decomp", default=None)
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    RC = L.RetailCalls(a.elf)
    M = RC.M
    RS = L.load_retail()
    stripped = {int(x.split("\t")[0], 16) for x in open(a.stripped).read().splitlines() if x}
    ovr = {int(Path(p).stem, 16) for p in glob.glob(str(L.ROOT / "overrides" / "*.c")) if re.fullmatch(r"[0-9a-f]{8}", Path(p).stem)}
    shape = {}
    for fa in RC.order:
        try:
            fn = RC.fn(fa)
        except KeyError:
            continue
        s = thunk_shape(M, fn)
        if s and s[0] != fa:
            shape[fa] = s
    print("retail: %d functions, %d are pass-through thunks" % (len(RC.order), len(shape)), file=sys.stderr)

    memo = {}

    def eff(fa, depth=0):
        """(ni, nf) the function takes in effect: its own reads, or the callee's through the registers a thunk leaves alone"""
        if fa in memo:
            return memo[fa]
        r = RS.get(fa)
        ni, nf = (r["ni"], r["nf"]) if r else (0, 0)
        if fa in shape and depth < 6:
            callee, a0, written = shape[fa]
            cni, cnf = eff(callee, depth + 1)
            keep = [k for k in range(cni) if (k + 4) not in written or (k == 0 and a0 in ("load", "move"))]
            ni = max(ni, (max(keep) + 1) if keep else 0)
            nf = max(nf, cnf)
        memo[fa] = (ni, nf)
        return memo[fa]

    rows = []
    for d in F.fns:
        if not d["def"] or d["ukind"] != "mirror" or d["a"] is None or d["a"] not in shape:
            continue
        fa = d["a"]
        if fa in stripped or fa in ovr:
            continue
        callee, a0, written = shape[fa]
        ni, nf = eff(fa)
        kinds = d["params"]
        c_ints = sum(1 for k in kinds if k not in ("f", "d", "v"))
        c_flts = sum(1 for k in kinds if k in ("f", "d"))
        status = "OK" if (c_ints >= ni and c_flts >= nf) else "SHORT"
        rows.append((status, fa, d, callee, a0, ni, nf, c_ints, c_flts))
    rows.sort(key=lambda r: (r[0] != "SHORT", r[1]))
    out = open(a.tsv, "w") if a.tsv else None
    rules = open(a.rules, "w") if a.rules else None
    nshort = 0
    nrules = 0
    for st, fa, d, callee, a0, ni, nf, ci, cf in rows:
        s = "%-5s %08x %s (%s:%d) takes %d int + %d flt in C, forwards %d + %d to %08x (a0 %s)" % (st, fa, d["name"], F.short(d["file"]), d["line"], ci, cf, ni, nf, callee, a0)
        print(s)
        if out:
            out.write(s + "\n")
        if st == "SHORT":
            nshort += 1
            # the rewrite is mechanical when the thunk defines no argument register but a0 (kept, loaded from a0 or moved), the callee takes no float and fewer than 8 integers
            # (8 is a variadic callee's register spill: printf and friends)
            wr = shape[fa][2]
            if rules and nf == 0 and ni < 8 and a0 in ("kept", "load", "move") and not (wr - {4}):
                rules.write("%08x\t%d\t%s\t%08x\n" % (fa, ni, a0, callee))
                nrules += 1
    print("thunks compiled from C: %d, of which %d take fewer parameters than the retail callee reads (%d rewritable by the mirror rule)" % (len(rows), nshort, nrules), file=sys.stderr)


if __name__ == "__main__":
    main()
