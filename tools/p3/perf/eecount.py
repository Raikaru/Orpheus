#!/usr/bin/env python3
"""EE float rule census from a P4_EE_COUNT build's `p4pc ee_count:` lines (an earlier batch; docs/p3/OVERHEAD.md).

    eecount.py RUN.out [--window BENCH|a,b]

Per game frame: calls of the EE adder (add.s / sub.s), how many had opposite signs with an exponent gap of two or more (the only case where the EE adder can differ from the
host's round-toward-zero add), how many results DID differ from the plain round-toward-zero add, how many had a denormal / zero / exponent-255 operand, how many results flushed,
and the same for divides (EE: round to nearest; host RZ: truncated) and square roots. Cumulative counters are printed every 1000 flips: the window uses the rows inside it.
"""
import argparse
import re
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--window", default="BENCH")
    a = ap.parse_args()
    txt = open(a.out, errors="replace").read()
    rows = []
    for m in re.finditer(r"p4pc ee_count: flip (\d+)((?: \w+=\d+)+)", txt):
        d = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", m.group(2))}
        rows.append((int(m.group(1)), d))
    if len(rows) < 2:
        print("no ee_count rows (a P4_EE_COUNT build?)")
        return 1
    if a.window == "BENCH":
        x = re.search(r"flip=(\d+) BENCH_START", txt)
        y = re.search(r"flip=(\d+) BENCH_END", txt)
        lo, hi = (int(x.group(1)), int(y.group(1))) if x and y else (rows[0][0], rows[-1][0])
    else:
        lo, hi = (int(v) for v in a.window.split(","))
    inside = [r for r in rows if lo <= r[0] <= hi + 1000]
    first = max((r for r in rows if r[0] <= lo), key=lambda r: r[0], default=rows[0])
    last = min((r for r in rows if r[0] >= hi), key=lambda r: r[0], default=rows[-1])
    frames = last[0] - first[0]
    if frames <= 0:
        print("empty window", lo, hi, [r[0] for r in rows][:12])
        return 1
    d = {k: last[1][k] - first[1][k] for k in last[1]}
    print(f"{a.out}: flips {first[0]}..{last[0]} ({frames} frames)")

    def pf(k):
        return d[k] / frames
    for k in d:
        print(f"  {k:16s} {pf(k):12.1f} per frame")
    ad = d["add"] or 1
    print(f"  adds with opposite signs and an exponent gap >= 2 (EE may differ): {100.0*d['add_opp_d2']/ad:.1f}% of adds")
    print(f"  adds whose EE result differs from the host's plain RZ add:        {100.0*d['add_diff_rz']/ad:.2f}% of adds ({d['add_diff_rz']/max(1,d['add_opp_d2'])*100:.1f}% of the gap>=2 opposite-sign ones)")
    print(f"  adds with an exponent-255 operand / denormal operand / zero operand: {100.0*d['add_e255']/ad:.4f}% / {100.0*d['add_denorm_in']/ad:.4f}% / {100.0*d['add_zero_in']/ad:.1f}%")
    dv = d["div"] or 1
    print(f"  divides whose EE (nearest) result differs from the host's RZ divide: {100.0*d['div_diff_rz']/dv:.1f}% of {d['div']/frames:.0f} per frame; divide by zero {d['div_zero']/frames:.2f} per frame")
    sq = d["sqrt"] or 1
    print(f"  square roots differing from the host's RZ sqrt: {100.0*d['sqrt_diff_rz']/sq:.1f}% of {d['sqrt']/frames:.0f} per frame; negative operand {d['sqrt_neg']/frames:.2f} per frame; rsqrt {d['rsqrt']/frames:.1f} per frame")
    return 0


if __name__ == "__main__":
    sys.exit(main())
