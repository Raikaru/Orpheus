#!/usr/bin/env python3
"""Split every frame's work into GL-driver stalls and the rest (an earlier batch; docs/p3/OVERHEAD.md).

    stallsplit.py FLIP.csv --out RUN.out --gl GL.csv [--window BENCH|a,b] [--skew-ns N | --auto-skew] [--label TEXT] [--json F]

For each flip in the window: work = wall - idle (the frame's own time in a real-time run; the host time of a flat-out run), `swap` = the time of swap_window_api rows inside the flip's
interval, `gl_other` = the other GL rows of 1 ms or more (buffer uploads, texture uploads, compile/link, sync calls), `rest` = work - swap - gl_other: the game's own CPU work
plus waits that no stream saw. Prints p50/p95/p99/p99.9/max of work, swap and rest, and how many frames over 34 / 50 / 100 ms work would have been under it without the GL stalls.
The GL trace keeps rows of 1 ms or more only (except compile/link/texture uploads): a sum of small calls is in `rest`.
"""
import argparse
import bisect
import collections
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--out")
    ap.add_argument("--gl", required=True)
    ap.add_argument("--window", default="BENCH")
    ap.add_argument("--skew-ns", type=int, default=0)
    ap.add_argument("--auto-skew", action="store_true")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    rows = flipio.load(a.trace)
    win = None
    if a.window == "BENCH" and a.out:
        t = open(a.out, errors="replace").read()
        x, y = re.search(r"flip=(\d+) BENCH_START", t), re.search(r"flip=(\d+) BENCH_END", t)
        if x and y:
            win = (int(x.group(1)), int(y.group(1)))
    elif "," in a.window:
        win = tuple(int(v) for v in a.window.split(","))
    rows = [r for r in rows if win[0] < r[0] <= win[1]] if win else [r for r in rows if r[0] > 600]
    gl = []
    with open(a.gl) as f:
        for r in csv.DictReader(f):
            gl.append((int(r["timestamp_ns"]), int(r["timestamp_ns"]) + int(r["duration_ns"]), r["kind"]))
    skew = a.skew_ns
    if a.auto_skew:
        sw = sorted(e for s, e, k in gl if k == "swap_window_api")
        fl = sorted(r[1] for r in flipio.load(a.trace))
        d = []
        for e in sw[:3000]:
            i = bisect.bisect_left(fl, e)
            c = [fl[j] - e for j in (i - 1, i) if 0 <= j < len(fl)]
            if c:
                d.append(min(c, key=abs))
        d.sort()
        if d:
            skew = d[len(d) // 2]
    gl = sorted((s + skew, e + skew, k) for s, e, k in gl)
    starts = [g[0] for g in gl]
    work, swap, other, rest = [], [], [], []
    for flip, now, wall, cpu, idle in rows:
        lo, hi = now - wall, now
        i = bisect.bisect_left(starts, lo - 3_000_000_000)
        sw = ot = 0
        while i < len(gl) and gl[i][0] < hi:
            s, e, k = gl[i]
            ov = max(0, min(e, hi) - max(s, lo))
            if k == "swap_window_api":
                sw += ov
            else:
                ot += ov
            i += 1
        w = wall - idle
        work.append(w / 1e6)
        swap.append(sw / 1e6)
        other.append(ot / 1e6)
        rest.append(max(0.0, (w - sw - ot) / 1e6))
    n = len(rows)
    print(f"{a.label}: {n} flips, window {win}, GL clock skew {skew/1e6:.1f} ms")
    for name, v in (("work (wall - idle)", work), ("  swap rows", swap), ("  other GL rows >= 1 ms", other), ("  rest (game CPU + unseen waits)", rest)):
        print(f"  {name:34s} ms: mean {sum(v)/n:6.2f}  p50 {pct(v,50):6.2f}  p95 {pct(v,95):6.2f}  p99 {pct(v,99):6.2f}  p99.9 {pct(v,99.9):7.2f}  max {max(v):8.2f}")
    for t in (25, 33.4, 50, 100):
        a1 = sum(1 for x in work if x > t)
        a2 = sum(1 for x in rest if x > t)
        print(f"  frames over {t:g} ms of work: {a1} with the GL stalls, {a2} without")
    return 0


if __name__ == "__main__":
    sys.exit(main())
