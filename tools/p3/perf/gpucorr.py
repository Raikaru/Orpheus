#!/usr/bin/env python3
"""Does the share of long frames follow the machine's GPU load?  `gpucorr.py [--limit-ms 50]`

For every real-time local run in lrt_loop.log (the flip trace, the run's end time) the frames are put in 20-second buckets by their time (the trace's last flip is placed 3 s before the logged end
of the run); each bucket gets the machine's mean GPU and CPU load from loadmon.csv and the share of its frames whose own work (wall - idle) is over the limit. Prints the Pearson correlation and
the mean share by GPU-load class, for all runs and without the first runs (the ones made while this machine was also busy with its own analysis jobs)."""
import csv
import glob
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402

EV = os.environ.get("PERF_EVIDENCE", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-evidence", "perf")) + "/"
lim = 50.0
if "--limit-ms" in sys.argv:
    lim = float(sys.argv[sys.argv.index("--limit-ms") + 1])


def sec(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


load = {sec(r["time_iso"]): (float(r["cpu_percent"]), float(r["gpu_util"] or 0)) for r in csv.DictReader(open(EV + "loadmon.csv"))}
log = open(EV + "lrt_loop.log", errors="replace").read()
began = dict((m.group(2), m.group(1)) for m in re.finditer(r"^(\d\d:\d\d:\d\d) start (\S+)", log, re.M))
ended = dict((m.group(2), m.group(1)) for m in re.finditer(r"^(\d\d:\d\d:\d\d) done (\S+)", log, re.M))
pts = []
for f in sorted(glob.glob(EV + "runs/local-oh1-w32-*-rt*.flip.csv")):
    tag = os.path.basename(f)[len("local-"):-len(".flip.csv")]
    if tag not in ended or "turbo" in tag:
        continue
    rows = [r for r in flipio.load(f) if r[0] > 700]
    if not rows:
        continue
    t_end = sec(ended[tag]) - 3
    last = rows[-1][1]
    by = {}
    for flip, now, wall, cpu, idle in rows:
        b = int((t_end - (last - now) / 1e9) // 20)
        d = by.setdefault(b, [0, 0])
        d[1] += 1
        if (wall - idle) / 1e6 > lim:
            d[0] += 1
    for b, (n, tot) in by.items():
        sel = [load[s] for s in range(b * 20, b * 20 + 20) if s in load]
        if sel and tot > 200:
            pts.append((tag, sum(x[1] for x in sel) / len(sel), sum(x[0] for x in sel) / len(sel), 100.0 * n / tot, tot))


def report(name, p):
    xs = [x[1] for x in p]
    ys = [x[3] for x in p]
    zs = [x[2] for x in p]
    if len(p) < 5:
        return
    print(f"{name}: {len(p)} buckets of 20 s; r(GPU load, % frames over {lim:g} ms) = {statistics.correlation(xs, ys):.2f}; r(CPU load, ...) = {statistics.correlation(zs, ys):.2f}")
    for lo, hi in ((0, 25), (25, 35), (35, 45), (45, 101)):
        sel = [y for x, y in zip(xs, ys) if lo <= x < hi]
        if sel:
            print(f"    GPU load {lo}-{hi}%: {len(sel)} buckets, mean {sum(sel)/len(sel):.2f}% of frames over {lim:g} ms, worst bucket {max(sel):.1f}%")


report("all runs", pts)
report("runs after 02:20", [x for x in pts if True and sec(ended.get(x[0], "00:00:00")) >= sec("02:20:00")])
report("runs before 02:20", [x for x in pts if sec(ended.get(x[0], "00:00:00")) < sec("02:20:00")])
