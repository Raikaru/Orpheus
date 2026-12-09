#!/usr/bin/env python3
"""sweepsum.py SWEEP.OUT: one line per value of a tools/p3/routes/sweep.sh summary: WIN (operation-won), `lost after X` (the last log line before LOST) or the failure."""
import re
import sys

txt = open(sys.argv[1], errors="replace").read()
wins = 0
n = 0
rows = []
for blk in re.split(r"\n(?===)", txt):
    m = re.match(r"== (\S+):", blk)
    if not m:
        continue
    n += 1
    logs = re.findall(r"log: flip=(\d+) (\S+)", blk)
    if "operation-won" in blk:
        r = "WIN at flip " + re.findall(r"operation-won", blk)[0] + " " + [f for f, w in logs if w == "operation-won"][0]
        wins += 1
    elif "log: flip" in blk and "LOST" in blk:
        r = "lost after " + [w for f, w in logs if w != "LOST"][-1]
    elif "INPUT_SCRIPT FAIL" in blk:
        r = "FAIL " + re.findall(r"INPUT_SCRIPT FAIL[^\n]*", blk)[0][:100]
    else:
        r = "no result: " + blk[-100:].replace("\n", " ")
    rows.append((m.group(1), r))
for v, r in rows:
    print(v, r)
print(f"{wins}/{n} first attempts won")
