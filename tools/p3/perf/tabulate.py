#!/usr/bin/env python3
"""A markdown table of frame-time distributions for many runs.

    tabulate.py RUNDIR PREFIX [--scenes a,d,e,c,b,visit,day] [--suffix rt1]

For each run `RUNDIR/<PREFIX>-<scene>-<mode>[-suffix].flip.csv` (and the .out beside it for the BENCH window; whole trace after 600 flips otherwise) prints one row.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402
import flipstats  # noqa: E402

NAMES = {"a": "lounge", "d": "camp menu", "e": "Tartarus entrance", "c": "Thebel corridor", "b": "fight, command wheel", "visit": "visit (floor, 2 fights)", "day": "day change to Tartarus"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rundir")
    ap.add_argument("pattern", help="file stem with {s} for the scene, e.g. local-oh1-w32-{s}-rt")
    ap.add_argument("--scenes", default="a,d,e,c,b,visit,day")
    ap.add_argument("--work", action="store_true", help="also print the frame's own work (wall - idle) columns")
    a = ap.parse_args()
    hdr = "| scene | flips | flips/s | wall p50 | p95 | p99 | p99.9 | max | frames >34 ms | >50 | >100 | >200 | work p99 | work max |"
    print(hdr)
    print("|" + "---|" * (hdr.count("|") - 1))
    for s in a.scenes.split(","):
        stem = os.path.join(a.rundir, a.pattern.format(s=s))
        if not os.path.exists(stem + ".flip.csv"):
            continue
        rows = flipio.load(stem + ".flip.csv")
        win = flipstats.window_from_out(stem + ".out") if os.path.exists(stem + ".out") else None
        rows = [r for r in rows if (win[0] < r[0] <= win[1])] if win else [r for r in rows if r[0] > 600]
        if not rows:
            continue
        st = flipstats.stats(rows)
        w = st["wall"]
        print(f"| {NAMES.get(s, s)} | {st['n']} | {st['fps']:.1f} | {w['p50']:.1f} | {w['p95']:.1f} | {w['p99']:.1f} | {w['p999']:.1f} | {w['max']:.1f} | "
              f"{st['over']['34']} | {st['over']['50']} | {st['over']['100']} | {st['over']['200']} | {st['work']['p99']:.1f} | {st['work']['max']:.1f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
