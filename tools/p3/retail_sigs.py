#!/usr/bin/env python3
"""The calling-convention shape of every retail function, read from the executable's instructions (addresses and numbers only, no code): tools/p3/data/retail_sigs.tsv.

The decomp's C spells functions in the register view of Ghidra; the host is i386, where every argument is a stack word in declaration order and the result class decides
eax or st(0). The audits (tools/p3/audit_*.py) compare what a function *declares* with what the retail code *does*, and this is the retail side. For each function
(the census of tools/p3/data/function_state.tsv plus the function starts of retail_fnptr_starts.txt) it records, from a data-flow over the instructions
(tools/p3/mips2c_ee.py's liveness and result inference, with unsupported words treated as opaque):

    ni     integer arguments the function reads before writing them (a0..a3, t0..t3: the highest register read + 1)
    nf     float arguments (f12..: highest + 1)
    ptr    bitmask of the integer arguments used as the base of a load or store before they are written
    wide   bitmask of the integer arguments used by a 64-bit-only operation (daddu, dsll, sd, ...) before they are written: a real u64 / s64 parameter
    ret    the class of the result this function leaves (v none, i $v0, f $f0, ? both written, paths disagree)
    rv/rf  how many direct callers read $v0 / $f0 after calling it (as an operand, an argument or a store)
    th     how many callers neither read it nor overwrite it before they return (the result is handed on: a tail call counts too)
    nc     number of direct callers (jal and tail `j`)
    fp     1 when a retail table or a lui/addiu pair holds the function's address (a callback)
    rsrc   where the result register's value comes from at the returns: n (untouched), v (written here), f ($f0 written), c (the last call's result handed on)
    rvt    the readers of the result counting those behind a chain of pass-throughs: rv + rf, plus the rvt of every caller that returns this function's result on (`jal f` ... `jr ra`
           with $v0 untouched, or a tail `j f`). `void spawn(t) { ...; create(t); }` has no reader of its own; its caller `T *seq(t) { ...; spawn(t); }` returns it and the
           scheduler reads that: rv = 0, rvt = 1. A void C definition of a function with rvt > 0 hands the reader whatever eax held (tools/p3/audit_results.py: READ-T)
    fpt    1 when the function, or a caller it hands its result on to, is a callback (the readers are indirect)
    thby   the callers that return this function's result on (the edges behind rvt), comma-separated retail addresses, - for none

    python tools/p3/retail_sigs.py --elf SLUS_216.21 [--out tools/p3/data/retail_sigs.tsv]
"""
import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mips2c_ee as M  # noqa: E402

ROOT = HERE.parent.parent
WIDE_SHIFTS = {"dsll", "dsrl", "dsra", "dsll32", "dsrl32", "dsra32", "dsllv", "dsrlv", "dsrav"}
WIDE_ARITH = {"daddu", "dadd", "dsubu", "dsub"}
DEFAULT_ELF = [os.environ.get("P3_ELF", ""),
               str(Path.home() / ".local/share/Orpheus/Persona3FES/SLUS_216.21"),
               str(Path.home() / ".local/share/p3pc/Persona3FES/SLUS_216.21")]


def decode_lenient(pc, w):
    try:
        return M.decode(pc, w)
    except M.Unsupported:
        i = M.Ins(pc, w)
        i.mn = "unk"
        return i


class Sigs(M.Translator):
    def __init__(self, word):
        super().__init__(word, {"func": [], "sig": {}, "jt": {}, "icall": {}})

    def read(self, fn):
        fn.ins = [decode_lenient(pc, self.word(pc)) for pc in range(fn.addr, fn.end, 4)]

    def ret_sources(self, fn):
        """where the value in $v0/$f0 at each return comes from, over every path: n (never written: the caller's own value), v (an instruction of this function wrote $v0), f
        ($f0 written), c (the result of the last call, handed on: a pass-through, which an i386 void function also hands on by accident)"""
        ins = fn.ins
        n = len(ins)
        info = [M.regs(i) for i in ins]
        before = [None] * n
        before[0] = frozenset("n")
        work = [0]
        exits = set()
        while work:
            j = work.pop()
            st = before[j]
            gd, _, fd, _ = info[j]
            if j >= 1 and M.is_call(ins[j - 1]):
                out = frozenset("c")
            elif M.V0 in gd:
                out = frozenset("v")
            elif 0 in fd:
                out = frozenset("f")
            else:
                out = st
            if j >= 1 and ins[j - 1].mn == "jr" and ins[j - 1].rs == M.RA:
                exits |= out
            if j >= 1 and ins[j - 1].mn == "j" and self.index(fn, ins[j - 1].tgt) is None:
                exits |= frozenset("c")
            for t in self.succs(fn, j):
                cur = before[t]
                if cur is None or not out <= cur:
                    before[t] = out if cur is None else cur | out
                    work.append(t)
        return "".join(sorted(exits)) or "-"

    def result_use(self, fn, k):
        """(v0 read, f0 read, the caller returns it on): what the instructions after the call at k do with the callee's result (as Translator.ret_after, with the three kinds apart)"""
        n = len(fn.ins)
        start = k + 2
        if start >= n:
            return False, False, False
        seen = set()
        stack = [(start, True, True)]
        read_i = read_f = through = False
        while stack:
            j, va, fa = stack.pop()
            if not (va or fa) or (j, va, fa) in seen:
                continue
            seen.add((j, va, fa))
            i = fn.ins[j]
            if M.is_call(i):
                for x in ([i, fn.ins[j + 1]] if j + 1 < n else [i]):
                    _, xu, _, xfu = M.regs(x)
                    read_f = read_f or (fa and 0 in xfu)
                    read_i = read_i or (va and M.V0 in xu)
                continue
            gd, gu, fd, fu = M.regs(i)
            if fa and 0 in fu:
                read_f = True
            if va and M.V0 in gu:
                read_i = True
            if M.V0 in gd:
                va = False
            if 0 in fd:
                fa = False
            if i.mn == "jr" and i.rs == M.RA and (va or fa):
                through = True
            for t in self.succs(fn, j):
                stack.append((t, va, fa))
        return read_i, read_f, through

    def wide_mask(self, fn):
        """integer arguments a 64-bit-only operation reads before the argument register is written (`move` is `daddu rd, rs, zero` and is not one)"""
        defined = set()
        mask = 0
        for i in fn.ins:
            gd, gu, _, _ = M.regs(i)
            wide = set()
            if i.mn in WIDE_SHIFTS:
                wide = {i.rt} if i.mn in ("dsll", "dsrl", "dsra", "dsll32", "dsrl32", "dsra32") else {i.rt, i.rs}
            elif i.mn in WIDE_ARITH and i.rs != 0 and i.rt != 0:
                wide = {i.rs, i.rt}
            elif i.mn in ("daddiu", "daddi") and i.rs != 0:
                wide = {i.rs}
            for r in wide:
                if r in M.ARG_INT and r not in defined:
                    mask |= 1 << M.ARG_INT.index(r)
            defined |= gd
            if M.is_call(i):
                break
        return mask

    def ptr_mask(self, fn):
        mask = 0
        defined = set()
        for i in fn.ins:
            gd, gu, _, _ = M.regs(i)
            if (i.mn in M.LOADS or i.mn in M.STORES or i.mn in ("lwc1", "swc1", "ldl", "ldr", "sdl", "sdr")) and i.rs in M.ARG_INT and i.rs not in defined:
                mask |= 1 << M.ARG_INT.index(i.rs)
            defined |= gd
        return mask


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", default="")
    ap.add_argument("--out", default=str(ROOT / "tools/p3/data/retail_sigs.tsv"))
    a = ap.parse_args()
    elf = next((c for c in [a.elf, os.environ.get("P3_ELF", "")] + DEFAULT_ELF if c and Path(c).is_file()), None)
    if elf is None:
        sys.exit("retail_sigs: no SLUS_216.21 (pass --elf or set P3_ELF)")
    word = M.load_elf(elf)
    tr = Sigs(word)
    sizes = M.function_sizes()
    starts = set(sizes)
    fp = ROOT / "config" / "retail_fnptr_starts.txt"
    fpt = set()
    if fp.is_file():
        import re
        fpt = {int(x, 16) for x in fp.read_text().split() if re.fullmatch(r"[0-9a-fA-F]{8}", x)}
        starts |= fpt
    # every word of the retail data that holds a function start is a callback target (tables of effect kinds, record callbacks, vtables: config/retail_fnptr_words.txt)
    wp = ROOT / "config" / "retail_fnptr_words.txt"
    if wp.is_file():
        import re
        for line in wp.read_text().splitlines():
            f = line.split()
            if len(f) == 2 and re.fullmatch(r"[0-9a-f]{8}", f[0]) and re.fullmatch(r"[0-9a-f]{8}", f[1]):
                v = int(f[1], 16)
                if v in sizes:
                    fpt.add(v)
    order = sorted(starts)
    fns = {}
    for k, addr in enumerate(order):
        end = addr + sizes[addr] if addr in sizes else (order[k + 1] if k + 1 < len(order) else addr + 4)
        if k + 1 < len(order) and order[k + 1] < end:
            end = order[k + 1]
        if end <= addr or end - addr > 0x20000:
            continue
        try:
            fns[addr] = M.Fn(addr, end, "f", None, None)
            tr.read(fns[addr])
        except KeyError:
            del fns[addr]
    rv, rf, nc, thru = {}, {}, {}, {}
    hand = {}      # callee -> the functions that return its result on
    taken = set(fpt)
    # direct callers: the class of the value each call leaves
    for addr, fn in fns.items():
        fret = None
        for k, i in enumerate(fn.ins):
            tgt = None
            if i.mn == "jal":
                tgt = i.tgt
            elif i.mn == "j" and tr.index(fn, i.tgt) is None and i.tgt in fns:
                tgt = i.tgt
                nc[tgt] = nc.get(tgt, 0) + 1
                thru[tgt] = thru.get(tgt, 0) + 1
                hand.setdefault(tgt, set()).add(addr)
                continue
            if tgt is None:
                if i.mn == "lui":      # a function address formed by lui + addiu/ori
                    for j in range(k + 1, min(k + 14, len(fn.ins))):
                        n = fn.ins[j]
                        if n.mn in ("addiu", "ori") and n.rs == i.rt:
                            v = ((i.uimm << 16) + n.imm) & 0xFFFFFFFF if n.mn == "addiu" else (i.uimm << 16) | n.uimm
                            if v in fns and v != addr:
                                taken.add(v)
                            break
                continue
            nc[tgt] = nc.get(tgt, 0) + 1
            if k + 1 >= len(fn.ins):
                continue
            if fret is None:
                try:
                    fret = tr.infer_ret(fn)
                except Exception:
                    fret = "i"
            ri, rfl, th = tr.result_use(fn, k)
            if ri and not rfl:
                rv[tgt] = rv.get(tgt, 0) + 1
            elif rfl and not ri:
                rf[tgt] = rf.get(tgt, 0) + 1
            elif ri and rfl:
                rv[tgt] = rv.get(tgt, 0) + 1
            if th and not ri and not rfl:
                thru[tgt] = thru.get(tgt, 0) + 1
                hand.setdefault(tgt, set()).add(addr)
    memo = {}

    def reach(f, visiting=()):
        """(readers, callback) behind f's result: its own callers that read it, and those of every function that returns it on"""
        if f in memo:
            return memo[f]
        n, cb = rv.get(f, 0) + rf.get(f, 0), f in taken
        for g in sorted(hand.get(f, ())):
            if g != f and g not in visiting:
                gn, gcb = reach(g, visiting + (f,))
                n, cb = n + gn, cb or gcb
        if not visiting:
            memo[f] = (n, cb)
        return n, cb

    rows = []
    for addr, fn in sorted(fns.items()):
        try:
            params = tr.infer_params(fn)
            ret = tr.infer_ret(fn)
        except Exception as e:   # noqa: BLE001
            print(f"retail_sigs: {addr:08x}: {e!r}", file=sys.stderr)
            continue
        ni = len(params) - params.count("f")
        nfl = params.count("f")
        rows.append((addr, fn.end - addr, ni, nfl, tr.ptr_mask(fn), tr.wide_mask(fn), ret, rv.get(addr, 0), rf.get(addr, 0), thru.get(addr, 0), nc.get(addr, 0), 1 if addr in taken else 0, tr.ret_sources(fn),
                     reach(addr)[0], 1 if reach(addr)[1] else 0, ",".join("%08x" % g for g in sorted(hand.get(addr, ()))) or "-"))
    # a retail tail-call thunk (`addiu sp,-16; sd ra; ld ra; j target; addiu sp,16`) reads none of the registers it forwards: it takes the shape of its target (a chain of
    # thunks resolves to its end), so a caller that passes fewer arguments than the thunk's C stand-in declares is judged against what the target reads (Izanagi 1690e024c6)
    by_addr = {r[0]: i for i, r in enumerate(rows)}
    for addr, fn in fns.items():
        if addr not in by_addr:
            continue
        seen, tgt = {addr}, tr.thunk_target(fn)
        while tgt is not None and tgt in fns and tgt not in seen:
            seen.add(tgt)
            nxt = tr.thunk_target(fns[tgt])
            if nxt is None:
                break
            tgt = nxt
        if tgt is not None and tgt in by_addr and tgt != addr:
            t = rows[by_addr[tgt]]
            r = rows[by_addr[addr]]
            rows[by_addr[addr]] = (r[0], r[1], t[2], t[3], t[4], t[5], t[6], r[7], r[8], r[9], r[10], r[11], t[12], r[13], r[14], r[15])
    with open(a.out, "w", newline="\n") as f:
        f.write("# Calling-convention shape of each retail function (tools/p3/retail_sigs.py; addresses and numbers only)\n")
        f.write("addr\tsize\tni\tnf\tptr\twide\tret\trv\trf\tth\tnc\tfp\trsrc\trvt\tfpt\tthby\n")
        for r in rows:
            f.write("%08x\t%d\t%d\t%d\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%d\t%d\t%s\n" % r)
    print(f"retail_sigs: {len(rows)} functions -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
