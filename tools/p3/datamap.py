#!/usr/bin/env python3
"""Data twin map by instruction alignment: the P3 address of a P4 data object, read off the byte-identical twin functions.

    python tools/p3/datamap.py --p3-asm P3/asm/code1.s --p4-asm P4/asm/code1.s [--out tools/p3/data/datamap2.tsv]

For every identical function pair of tools/p3/data/twinmap.tsv (equal length, same opcodes after address masking) the two instruction streams are
aligned position by position; where both name a data address -- a `%hi(D_x)`/`%lo(D_x)` symbol or a gp-relative displacement `off($28)` -- the pair
(P4 address, P3 address) gets a vote. The result is addresses only (no code, no bytes): `p4addr p3addr votes conflicts`. tools/p3/data/addrmap.tsv has
the same idea for symbol references only (549 rows); gp-relative variables (module structs, free-list words) are most of what RenderWare reads.
"""
import argparse
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "tools" / "p3" / "data"
P3_GP, P4_GP = 0x007D2CF0, 0x007690F0
INS = re.compile(r"\s*/\* \w+ ([0-9A-F]{8}) [0-9A-F]{8} \*/\s*(.*)")
HILO = re.compile(r"%(?:hi|lo)\((\w+)\)")
GPREL = re.compile(r"(-?0x[0-9A-Fa-f]+)\(\$28\)")
ADDR_NAME = re.compile(r"^(?:D|DAT|jtbl|PTR_DAT|func|FUN)_([0-9A-Fa-f]{8})")


def read_functions(path):
    """{start addr: [instruction text...]} from a spimdisasm .s file."""
    funcs, cur = {}, None
    with open(path, "r", errors="replace") as f:
        for line in f:
            if line.startswith("glabel"):
                cur = None
                continue
            m = INS.match(line)
            if not m:
                continue
            a = int(m.group(1), 16)
            if cur is None or (line.startswith("    /*") and False):
                cur = funcs.setdefault(a, [])
            cur.append(m.group(2).strip())
    return funcs


def read_functions_by_label(path):
    funcs, cur, start = {}, None, None
    with open(path, "r", errors="replace") as f:
        for line in f:
            if line.startswith("glabel"):
                cur = []
                start = None
                continue
            if line.startswith(("endlabel", "nonmatching")):
                continue
            m = INS.match(line)
            if m and cur is not None:
                if start is None:
                    start = int(m.group(1), 16)
                    funcs[start] = cur
                cur.append(m.group(2).strip())
    return funcs


def sym_addr(token, table):
    m = ADDR_NAME.match(token)
    if m:
        return int(m.group(1), 16)
    return table.get(token)


def read_names(*paths):
    out = {}
    pat = re.compile(r"^\s*(\w+)\s*=\s*0x([0-9a-fA-F]+)\s*;")
    for p in paths:
        if Path(p).is_file():
            for line in Path(p).read_text(errors="replace").splitlines():
                m = pat.match(line)
                if m:
                    out.setdefault(m[1], int(m[2], 16))
    return out


def refs(ins, gp, names):
    out = []
    for m in HILO.finditer(ins):
        a = sym_addr(m.group(1), names)
        out.append(("s", a))
    for m in GPREL.finditer(ins):
        out.append(("g", (gp + int(m.group(1), 16)) & 0xFFFFFFFF))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p3-asm", required=True)
    ap.add_argument("--p4-asm", required=True)
    ap.add_argument("--p3-decomp", default="")
    ap.add_argument("--p4-decomp", default="")
    ap.add_argument("--out", default=str(DATA / "datamap2.tsv"))
    a = ap.parse_args()
    f3 = read_functions_by_label(a.p3_asm)
    f4 = read_functions_by_label(a.p4_asm)
    n3 = read_names(*(Path(a.p3_decomp) / "config" / n for n in ("symbol_addrs.txt", "symbols_recovered.txt"))) if a.p3_decomp else {}
    n4 = read_names(*(Path(a.p4_decomp) / "config" / n for n in ("symbol_addrs.txt", "symbol_data_addrs.txt"))) if a.p4_decomp else {}
    votes = collections.defaultdict(collections.Counter)
    pairs = 0
    for line in (DATA / "twinmap.tsv").read_text().splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 10 or f[8] not in ("norm-exact", "norm-exact-ambig-resolved") or not f[5]:
            continue
        s4, s3 = int(f[0], 16), int(f[5], 16)
        i4, i3 = f4.get(s4), f3.get(s3)
        if not i4 or not i3 or len(i4) != len(i3):
            continue
        pairs += 1
        for x, y in zip(i4, i3):
            r4, r3 = refs(x, P4_GP, n4), refs(y, P3_GP, n3)
            if len(r4) != len(r3):
                continue
            for (k4, a4), (k3, a3) in zip(r4, r3):
                if k4 == k3 and a4 is not None and a3 is not None:
                    votes[a4][a3] += 1
    rows = []
    for a4, c in sorted(votes.items()):
        top, n = c.most_common(1)[0]
        rows.append((a4, top, n, sum(c.values()) - n))
    Path(a.out).write_text("# P4 data address -> P3 data address from identical twin functions, by instruction alignment (addresses only)\n"
                           "# p4addr\tp3addr\tvotes\tconflicting_votes\n" + "".join("%08x\t%08x\t%d\t%d\n" % r for r in rows), encoding="utf-8")
    print(f"datamap: {pairs} twin pairs aligned, {len(rows)} P4 data addresses, "
          f"{sum(1 for r in rows if r[3] == 0)} without conflicting votes", file=sys.stderr)


if __name__ == "__main__":
    main()
