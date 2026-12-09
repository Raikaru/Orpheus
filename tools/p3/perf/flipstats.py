#!/usr/bin/env python3
"""Frame-time distributions from a P4PC_FLIP_TRACE csv (an earlier batch; docs/p3/OVERHEAD.md).

    flipstats.py TRACE.csv [--out RUN.out] [--window BENCH|a,b] [--worst N] [--json FILE] [--label TEXT]

The csv rows are `flip,now_ns,wall_ns,cpu_ns,idle_ns`: the host time since the previous flip, the game thread's CPU time over it and the time the scheduler waited for a
tick (real-time runs only; wall - idle is the frame's own work). With --out RUN.out the BENCH_START / BENCH_END flips of the route (`flip=N BENCH_START` lines of the run's
output) select the window; --window a,b takes flips a..b; no window = the whole trace after the first 600 flips (the load).
Prints p50/p90/p95/p99/p99.9/max of wall, CPU and work (wall - idle) in ms, the cadence (flips of <=1, 2, 3, 4+ 60 Hz ticks, as p4diag counts them), and the worst flips.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402


def pct(sorted_vals, p):
    if not sorted_vals:
        return float("nan")
    i = min(len(sorted_vals) - 1, max(0, int(round(p / 100.0 * (len(sorted_vals) - 1)))))
    return sorted_vals[i]


def load(path):
    return flipio.load(path)


def window_from_out(path):
    txt = open(path, errors="replace").read()
    a = re.search(r"flip=(\d+) BENCH_START", txt)
    b = re.search(r"flip=(\d+) BENCH_END", txt)
    if a and b:
        return int(a.group(1)), int(b.group(1))
    return None


def stats(rows, tick_ms=1000.0 / 60.0):
    wall = sorted(r[2] / 1e6 for r in rows)
    cpu = sorted(r[3] / 1e6 for r in rows if r[3] != (1 << 64) - 1)
    work = sorted((r[2] - r[4]) / 1e6 for r in rows)
    out = {"n": len(rows)}
    for name, v in (("wall", wall), ("cpu", cpu), ("work", work)):
        out[name] = {
            "mean": sum(v) / len(v) if v else float("nan"),
            "p50": pct(v, 50), "p90": pct(v, 90), "p95": pct(v, 95), "p99": pct(v, 99), "p999": pct(v, 99.9),
            "max": v[-1] if v else float("nan"),
        }
    tot = sum(r[2] for r in rows) / 1e9
    out["seconds"] = tot
    out["fps"] = len(rows) / tot if tot else float("nan")
    # cadence in 60 Hz ticks (rounded to the nearest tick), as p4diag's cad=a/b/c/d
    cad = [0, 0, 0, 0]
    for r in rows:
        t = int(round(r[2] / 1e6 / tick_ms))
        cad[min(3, max(0, t - 1))] += 1
    out["cadence"] = cad
    out["over"] = {str(t): sum(1 for r in rows if r[2] / 1e6 > t) for t in (20, 34, 42, 50, 67, 100, 200)}
    out["over_work"] = {str(t): sum(1 for r in rows if (r[2] - r[4]) / 1e6 > t) for t in (8, 16.7, 25, 33.4, 50, 100)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace")
    ap.add_argument("--out")
    ap.add_argument("--window")
    ap.add_argument("--worst", type=int, default=12)
    ap.add_argument("--json")
    ap.add_argument("--label", default="")
    ap.add_argument("--skip", type=int, default=600)
    a = ap.parse_args()
    rows = load(a.trace)
    win = None
    if a.window == "BENCH" and a.out:
        win = window_from_out(a.out)
    elif a.window and "," in a.window:
        x, y = a.window.split(",")
        win = (int(x), int(y))
    if win:
        rows = [r for r in rows if win[0] < r[0] <= win[1]]
    else:
        rows = [r for r in rows if r[0] > a.skip]
    if not rows:
        print("no rows in the window", win, file=sys.stderr)
        return 1
    s = stats(rows)
    s["window"] = win
    s["label"] = a.label
    print(f"{a.label or a.trace}: window {win or 'all after skip'}: {s['n']} flips, {s['seconds']:.1f} s, {s['fps']:.1f} flips/s")
    for name in ("wall", "cpu", "work"):
        d = s[name]
        print(f"  {name:5s} ms: mean {d['mean']:.2f}  p50 {d['p50']:.2f}  p90 {d['p90']:.2f}  p95 {d['p95']:.2f}  p99 {d['p99']:.2f}  p99.9 {d['p999']:.2f}  max {d['max']:.2f}")
    print(f"  cadence (60 Hz ticks 1/2/3/4+): {s['cadence']}   wall over ms: {s['over']}   work over ms: {s['over_work']}")
    worst = sorted(rows, key=lambda r: -r[2])[: a.worst]
    print("  worst flips (flip, wall ms, cpu ms, idle ms):")
    for r in worst:
        print(f"    {r[0]:8d}  {r[2]/1e6:8.2f}  {(r[3]/1e6 if r[3] != (1<<64)-1 else float('nan')):8.2f}  {r[4]/1e6:8.2f}")
    s["worst"] = [{"flip": r[0], "now_ns": r[1], "wall_ms": r[2] / 1e6, "cpu_ms": r[3] / 1e6, "idle_ms": r[4] / 1e6} for r in worst]
    if a.json:
        json.dump(s, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
