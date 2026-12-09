#!/usr/bin/env python3
"""The quiet-machine repeat of the entrance: runs/local-oh1-w32-e-rt-q<cfg><i>.flip.csv with the machine's load from loadmon.csv (a markdown table)."""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402
import flipstats  # noqa: E402

EV = os.environ.get("PERF_EVIDENCE", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-evidence", "perf")) + "/"
log = open(EV + "lrt_loop.log", errors="replace").read()
began = dict((m.group(2), m.group(1)) for m in re.finditer(r"^(\d\d:\d\d:\d\d) start (\S+)", log, re.M))
ended = dict((m.group(2), m.group(1)) for m in re.finditer(r"^(\d\d:\d\d:\d\d) done (\S+)", log, re.M))
load = list(csv.DictReader(open(EV + "loadmon.csv")))


def sec(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


print("| rep | config | made at | machine GPU load mean (max) | CPU load | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 | >200 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for i in (1, 2):
    for cfg in ("rt0", "rt1"):
        tag = f"oh1-w32-e-rt-q{cfg}{i}"
        f = EV + f"runs/local-{tag}.flip.csv"
        if not os.path.exists(f):
            continue
        win = flipstats.window_from_out(f.replace(".flip.csv", ".out"))
        rs = [r for r in flipio.load(f) if win and win[0] < r[0] <= win[1]]
        st = flipstats.stats(rs)
        w = st["wall"]
        sel = [r for r in load if sec(began[tag]) <= sec(r["time_iso"]) <= sec(ended[tag])]
        g = [float(r["gpu_util"] or 0) for r in sel]
        c = [float(r["cpu_percent"]) for r in sel]
        print(f"| {i} | {cfg} | {began[tag]} | {sum(g)/len(g):.0f}% ({max(g):.0f}%) | {sum(c)/len(c):.0f}% | {st['fps']:.1f} | {w['p50']:.1f} | {w['p95']:.1f} | {w['p99']:.1f} | {w['p999']:.1f} | {w['max']:.1f} | "
              f"{st['over']['34']} | {st['over']['50']} | {st['over']['100']} | {st['over']['200']} |")
