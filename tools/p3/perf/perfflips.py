#!/usr/bin/env python3
"""Instructions per FRAME (not just the mean): distribution and the worst frames' category breakdown (an earlier batch; docs/p3/OVERHEAD.md).

    perfflips.py PERF.txt.gz --bin p3pc-lx --trace FLIP.csv [--window a,b] [--thread TID] [--worst 12] [--json F]

Same input as perfcat.py (perf record -e instructions:u -c <period> of the game thread, CLOCK_MONOTONIC) plus the run's P4PC_FLIP_TRACE csv. Each flip's interval
(now - wall, now] gets the samples that fall in it; the frame's "game-owned" instructions are those in the executable (the GL driver and system libraries are
counted apart, as they are not the port's to remove). Prints p50/p90/p95/p99/p99.9/max of the game-owned instructions per frame, and for the worst frames the
categories (profcat's rules, inlined helpers first) with their instructions. Instruction counts do not move with the machine's load, so this is the frame-time
distribution of the CPU work alone; multiply by cycles per instruction of the target (cycles per instruction on the sampled host: perfcat.py).
"""
import argparse
import bisect
import collections
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402
import profcat  # noqa: E402


def pct(v, p):
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else float("nan")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("perf")
    ap.add_argument("--bin", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--window")
    ap.add_argument("--period", type=int, default=0)
    ap.add_argument("--thread", type=int, default=0)
    ap.add_argument("--worst", type=int, default=12)
    ap.add_argument("--json")
    ap.add_argument("--skip", type=int, default=600)
    a = ap.parse_args()
    import re
    period = a.period
    if not period:
        m = re.search(r"\.p(\d+)\.", os.path.basename(a.perf))
        period = int(m.group(1)) if m else 250000
    rows = flipio.load(a.trace)
    if a.window:
        lo, hi = (int(x) for x in a.window.split(","))
        rows = [r for r in rows if lo < r[0] <= hi]
    else:
        rows = [r for r in rows if r[0] > a.skip]
    if not rows:
        print("no flips", file=sys.stderr)
        return 1
    opened = gzip.open(a.perf, "rt", errors="replace") if a.perf.endswith(".gz") else open(a.perf, errors="replace")
    cnt = collections.Counter()
    samples = []
    for line in opened:
        p = line.split()
        if len(p) < 4:
            continue
        try:
            tid = int(p[0])
        except ValueError:
            continue
        cnt[tid] += 1
        if a.thread and tid != a.thread:
            continue
        if not p[2].startswith("instructions"):
            continue
        sec, _, ns = p[1].rstrip(":").partition(".")
        samples.append((int(sec) * 1000000000 + int((ns + "000000000")[:9]), int(p[3], 16), tid, p[4].strip("()") if len(p) > 4 else ""))
    tid = a.thread or cnt.most_common(1)[0][0]
    dso_of = {}
    for t, ip, th, dso in samples:
        if dso and ip not in dso_of:
            dso_of[ip] = dso
    samples = [(t, ip) for t, ip, th, dso in samples if th == tid]
    samples.sort()
    times = [t for t, _ in samples]
    pcs = {ip for _, ip in samples}
    sym = profcat.sym_rows(a.bin, pcs)
    catof = {}
    for ip in pcs:
        fr = sym.get(ip, [])
        catof[ip] = profcat.categorize(fr, None) if fr and fr[0][0] not in ("??", "") else profcat.lib_category(dso_of.get(ip, ""))
    LIB = "GL driver / system libraries"
    LIBS = {profcat.lib_category(""), profcat.lib_category("[unknown]"), profcat.lib_category("libc.so.6"), profcat.lib_category("libLLVM.so"), profcat.lib_category("libSDL3.so"), "GL driver / system libraries"}
    per = []
    for flip, now, wall, cpu, idle in rows:
        lo, hi = now - wall, now
        i, j = bisect.bisect_right(times, lo), bisect.bisect_right(times, hi)
        c = collections.Counter(catof[ip] for _, ip in samples[i:j])
        own = sum(v for k, v in c.items() if k not in LIBS) * period
        lib = sum(v for k, v in c.items() if k in LIBS) * period
        per.append((flip, wall, own, lib, c))
    own = sorted(x[2] for x in per)
    tot = sorted(x[2] + x[3] for x in per)
    print(f"{a.trace}: {len(per)} flips, thread {tid}, period {period}")
    print("  game-owned instructions per frame (M): mean %.2f  p50 %.2f  p90 %.2f  p95 %.2f  p99 %.2f  p99.9 %.2f  max %.2f" % (
        sum(own) / len(own) / 1e6, pct(own, 50) / 1e6, pct(own, 90) / 1e6, pct(own, 95) / 1e6, pct(own, 99) / 1e6, pct(own, 99.9) / 1e6, own[-1] / 1e6))
    print("  incl. the driver (M):                  mean %.2f  p50 %.2f  p90 %.2f  p95 %.2f  p99 %.2f  p99.9 %.2f  max %.2f" % (
        sum(tot) / len(tot) / 1e6, pct(tot, 50) / 1e6, pct(tot, 90) / 1e6, pct(tot, 95) / 1e6, pct(tot, 99) / 1e6, pct(tot, 99.9) / 1e6, tot[-1] / 1e6))
    libc = sorted(sum(v for k, v in x[4].items() if k.startswith("libc")) * period for x in per)
    if libc[-1] > 0:
        print("  libc / libm instructions per frame (M; memcpy, memset, the math library): mean %.2f  p50 %.2f  p95 %.2f  p99 %.2f  p99.9 %.2f  max %.2f" % (
            sum(libc) / len(libc) / 1e6, pct(libc, 50) / 1e6, pct(libc, 95) / 1e6, pct(libc, 99) / 1e6, pct(libc, 99.9) / 1e6, libc[-1] / 1e6))
    worst = sorted(per, key=lambda x: -x[2])[: a.worst]
    med = pct(own, 50)
    print(f"  worst frames by game-owned instructions (median {med/1e6:.2f} M):")
    out = []
    for flip, wall, o, l, c in worst:
        parts = ", ".join(f"{k} {v*period/1e6:.2f}" for k, v in c.most_common(6) if k not in LIBS or k.startswith("libc"))
        print(f"    flip {flip:7d}: {o/1e6:7.2f} M ({o/med if med else 0:4.1f}x median), driver {l/1e6:6.2f} M, wall {wall/1e6:7.1f} ms: {parts}")
        out.append({"flip": flip, "own_M": o / 1e6, "lib_M": l / 1e6, "wall_ms": wall / 1e6, "cats_M": {k: v * period / 1e6 for k, v in c.items()}})
    # which categories make the top 1% frames what they are: category sum over frames above p99 vs the median frame
    p99 = pct(own, 99)
    hi_c = collections.Counter()
    nhi = 0
    for flip, wall, o, l, c in per:
        if o >= p99:
            nhi += 1
            hi_c.update(c)
    print(f"  the {nhi} frames at or above p99 ({p99/1e6:.2f} M): mean M instructions per frame by category")
    for k, v in hi_c.most_common(10):
        if k not in LIBS or k.startswith("libc"):
            print(f"    {k:50s} {v*period/nhi/1e6:7.2f}")
    if a.json:
        json.dump({"flips": len(per), "period": period, "own_M": {"mean": sum(own) / len(own) / 1e6, "p50": pct(own, 50) / 1e6, "p90": pct(own, 90) / 1e6, "p95": pct(own, 95) / 1e6,
                  "p99": pct(own, 99) / 1e6, "p999": pct(own, 99.9) / 1e6, "max": own[-1] / 1e6}, "worst": out}, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
