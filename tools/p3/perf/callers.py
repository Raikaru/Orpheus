#!/usr/bin/env python3
"""Who calls the EE float helpers (an earlier batch; docs/p3/OVERHEAD.md): the callers of p4pc_ee_add / sub / div / sqrt from a call-graph perf record.

    callers.py PERFREC.out --bin p3pc-lx [--leaf REGEX] [--top 25]

PERFREC.out is the output of `perfrec.sh` for a tag ending in -cg (a gzip + base64 block of `perf script --max-stack 3 -F ip,dso`: one block of lines per sample, the leaf pc first).
Every sample whose leaf (inlined helpers included: llvm-symbolizer --inlines) is in a function matching --leaf (default the EE float helpers) is attributed to the function that called
it (the second frame, again the outermost inlined function of that pc), and those to the source file's category (profcat). Prints the share of the helper's instructions per caller.
"""
import argparse
import base64
import collections
import gzip
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import profcat  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recout")
    ap.add_argument("--bin", required=True)
    ap.add_argument("--leaf", default=r"^(p4pc_ee_(add|sub|div|sqrt|rsqrt)|p4pc_ee_add_hw_bits|p4pc_ee_out_nearest|bits_of|float_of)")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    txt = open(a.recout, errors="replace").read()
    m = re.search(r"BASE64BEGIN\n(.*?)\nBASE64END", txt, re.S)
    if not m:
        print("no BASE64 block in", a.recout)
        return 1
    raw = gzip.decompress(base64.b64decode(m.group(1).replace("\n", ""))).decode(errors="replace")
    samples = []
    cur = []
    for line in raw.split("\n"):
        p = line.split()
        if not p:
            if cur:
                samples.append(cur)
            cur = []
            continue
        try:
            cur.append(int(p[0], 16))
        except ValueError:
            pass
    if cur:
        samples.append(cur)
    pcs = {pc for s in samples for pc in s[:3]}
    sym = profcat.sym_rows(a.bin, pcs)
    leaf_re = re.compile(a.leaf)

    def names(pc):
        fr = sym.get(pc, [])
        return [f for f, _ in fr], (fr[-1] if fr else ("??", ""))

    callers = collections.Counter()
    cats = collections.Counter()
    total = 0
    n_leaf = 0
    for s in samples:
        total += 1
        if not s:
            continue
        inl, _ = names(s[0])
        if not any(leaf_re.search(f) for f in inl):
            continue
        n_leaf += 1
        # the caller: the first frame after the leaf whose outermost function is not itself a helper
        who = "?"
        for pc in s[1:3]:
            ff, last = names(pc)
            if ff and not leaf_re.search(ff[-1]):
                who = ff[-1] + "  [" + profcat.categorize(sym.get(pc, []), None) + "]"
                break
        callers[who] += 1
    print(f"{total} samples, {n_leaf} in the EE float helpers ({100.0*n_leaf/max(1,total):.1f}% of the game thread's instructions, llvmpipe included)")
    for who, c in callers.most_common(a.top):
        print(f"  {100.0*c/max(1,n_leaf):5.1f}%  {who}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
