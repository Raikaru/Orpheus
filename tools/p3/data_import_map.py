#!/usr/bin/env python3
"""Evidence for the P3 address of a P4 data object that the P4 RenderWare library imports and the data twin map does not give (addresses only).

    python tools/p3/data_import_map.py --p3-asm P3/asm/code1.s --p4-asm P4/asm/code1.s ADDR [ADDR ...]

ADDR is the real P4 address (the `D_007246B0` names of the P4 decomp are not their addresses: `D_007246B0 = 0x007646b0`, see
the P4 decomp's symbols_recovered.txt; the library binds by the name's number, p4rw_manual.tsv rows carry that number). Two kinds of evidence:

  direct   the P4 function F4 that reads or writes ADDR (a `%hi/%lo` symbol or a gp-relative displacement) has a P3 twin F3 in
           tools/p3/data/twinmap.tsv whose instruction stream aligns with it (same opcodes once addresses are masked); the P3
           instruction at the same position names the P3 address.
  context  F4 is one of the 8-24 byte module Open/Close wrappers that the twin map cannot tell apart (`lw/addiu/sw` on a counter):
           the function that *registers* it (a `lui/addiu` of F4 as the argument of `RwEngineRegisterPlugin`-like calls) has a
           unique twin R3, and the instruction of R3 at the position where R4 forms F4 forms the P3 function F3 whose stream aligns
           with F4's. Context fixes F3 even when many P3 functions have F4's shape.

The output lists, per ADDR, the P3 addresses with their votes and the evidence rows. The executables' disassembly is an input; nothing is stored.
"""
import argparse
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from datamap import read_functions_by_label, read_names, P3_GP, P4_GP, ADDR_NAME, HILO, GPREL, DATA  # noqa: E402

GPADDR = re.compile(r"addiu\s+\$\d+,\s*\$28,\s*(-?0x[0-9A-Fa-f]+)")
FNREF = re.compile(r"%(?:hi|lo)\((func_[0-9A-Fa-f]{8}|FUN_[0-9A-Fa-f]{8})\)")
JAL = re.compile(r"^jal\s+(func_[0-9A-Fa-f]{8}|FUN_[0-9A-Fa-f]{8})")


def fn_addr(token):
    return int(token[-8:], 16)


def refs_of(ins, gp, names):
    """(kind, address) of every data reference of one instruction: hi/lo symbols and gp-relative displacements."""
    out = []
    for m in HILO.finditer(ins):
        tok = m.group(1)
        if tok.startswith(("func_", "FUN_")):
            continue
        a = names.get(tok)
        if a is None:
            mm = ADDR_NAME.match(tok)
            a = int(mm.group(1), 16) if mm else None
        out.append(("s", a))
    for m in GPREL.finditer(ins):
        out.append(("g", (gp + int(m.group(1), 16)) & 0xFFFFFFFF))
    for m in GPADDR.finditer(ins):  # the address of a gp-relative object (`addiu a0, gp, disp`)
        out.append(("g", (gp + int(m.group(1), 16)) & 0xFFFFFFFF))
    return out


def fnrefs_of(ins):
    out = [fn_addr(m.group(1)) for m in FNREF.finditer(ins)]
    m = JAL.match(ins)
    if m:
        out.append(fn_addr(m.group(1)))
    return out


def load_twins():
    """{p4 start: [(p3 start, method, confidence)]}"""
    twins = collections.defaultdict(list)
    for line in (DATA / "twinmap.tsv").read_text().splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 10 or not re.fullmatch(r"[0-9a-f]{8}", f[0]) or not re.fullmatch(r"[0-9a-f]{8}", f[5]):
            continue
        twins[int(f[0], 16)].append((int(f[5], 16), f[8], f[9]))
    return twins


def shape(ins):
    """The instruction with every address-like field removed: the opcode and the register operands."""
    s = re.sub(r"%(?:hi|lo)\([^)]*\)", "ADDR", ins)
    s = re.sub(r"-?0x[0-9A-Fa-f]+\(\$28\)", "GP($28)", s)
    s = re.sub(r"\$28,\s*-?0x[0-9A-Fa-f]+", "$28,GPOFF", s)
    s = re.sub(r"\b(?:func|FUN|D|DAT|jtbl|LAB|PTR_DAT)_[0-9A-Fa-f]{6,8}\b", "SYM", s)
    s = re.sub(r"\.L[0-9A-Fa-f]{8}", "L", s)
    return s


def aligned(i4, i3):
    """The common length when the two streams agree on shape at nearly every position (lengths within 8 instructions), else None."""
    n = min(len(i4), len(i3))
    if n == 0 or abs(len(i4) - len(i3)) > 8:
        return None
    bad = sum(1 for k in range(n) if shape(i4[k]) != shape(i3[k]))
    return n if bad * 50 <= n else None  # at most 2% of the positions differ (a delay slot filled the other way)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p3-asm", required=True)
    ap.add_argument("--p4-asm", required=True)
    ap.add_argument("--p3-decomp", default="")
    ap.add_argument("--p4-decomp", default="")
    ap.add_argument("addrs", nargs="+")
    a = ap.parse_args()
    f3 = read_functions_by_label(a.p3_asm)
    f4 = read_functions_by_label(a.p4_asm)
    n3 = read_names(*(Path(a.p3_decomp) / "config" / n for n in ("symbol_addrs.txt", "symbols_recovered.txt"))) if a.p3_decomp else {}
    n4 = read_names(*(Path(a.p4_decomp) / "config" / n for n in ("symbol_addrs.txt", "symbol_data_addrs.txt", "symbols_recovered.txt"))) if a.p4_decomp else {}
    twins = load_twins()
    # who forms which function address, by P4 function
    formers = collections.defaultdict(list)  # F4 -> [(R4 start, index)]
    for r4, ins in f4.items():
        for k, x in enumerate(ins):
            for t in fnrefs_of(x):
                if x.startswith("lui") or x.startswith("jal"):
                    formers[t].append((r4, k))
    for addr in a.addrs:
        t4 = int(addr, 16)
        users = []
        for s4, ins in f4.items():
            for k, x in enumerate(ins):
                if any(ka == t4 for _, ka in refs_of(x, P4_GP, n4)):
                    users.append((s4, k))
                    break
        print("P4 %08x: read or written by %d function(s): %s" % (t4, len(users), " ".join("%08x" % u for u, _ in users)))
        votes = collections.Counter()
        for s4, _ in users:
            cands = twins.get(s4, [])
            claim = sum(1 for c in cands)
            for s3, method, conf in cands:
                i4, i3 = f4[s4], f3.get(s3)
                if not i3:
                    continue
                n = aligned(i4, i3)
                for k in range(n or 0):
                    r4 = [x for x in refs_of(i4[k], P4_GP, n4) if x[1] == t4]
                    if not r4:
                        continue
                    r3 = refs_of(i3[k], P3_GP, n3)
                    if len(r3) == len(refs_of(i4[k], P4_GP, n4)):
                        idx = [x[1] for x in refs_of(i4[k], P4_GP, n4)].index(t4)
                        if r3[idx][1] is not None:
                            votes[r3[idx][1]] += 1
                            print("  direct  %08x -> %08x (%s/%s, %d claim(s)): %s | %s" % (s4, s3, method, conf, claim, i4[k], i3[k]))
            # context: the registrars of s4
            for r4, k in formers.get(s4, []):
                for r3, method, conf in twins.get(r4, []):
                    if method not in ("norm-exact", "norm-exact-ambig-resolved", "norm-prefix") or r3 not in f3:
                        continue
                    i4r, i3r = f4[r4], f3[r3]
                    if not aligned(i4r, i3r) or k >= len(i3r):
                        continue
                    ref3 = fnrefs_of(i3r[k])
                    if not ref3:
                        continue
                    s3 = ref3[0]
                    i3 = f3.get(s3)
                    n = aligned(f4[s4], i3) if i3 else None
                    if not n:
                        print("  context %08x registered in %08x (twin %08x) forms %08x, which does not align" % (s4, r4, r3, s3))
                        continue
                    for kk in range(n):
                        r4s = refs_of(f4[s4][kk], P4_GP, n4)
                        if any(x[1] == t4 for x in r4s):
                            r3s = refs_of(i3[kk], P3_GP, n3)
                            idx = [x[1] for x in r4s].index(t4)
                            if idx < len(r3s) and r3s[idx][1] is not None:
                                votes[r3s[idx][1]] += 1
                                print("  context %08x registered in %08x (twin %08x/%s) as %08x: %s | %s" % (s4, r4, r3, method, s3, f4[s4][kk], i3[kk]))
        print("  => %s" % (", ".join("%08x x%d" % kv for kv in votes.most_common()) or "no evidence"))


if __name__ == "__main__":
    main()
