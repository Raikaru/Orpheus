#!/usr/bin/env python3
"""Flat-out (P4PC_TURBO=1) CPU per game frame of win32 and win64 from flip traces: `turbotable.py RUNDIR [--suffix S]`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402
import flipstats  # noqa: E402

names = {"a": "lounge", "d": "camp menu", "e": "Tartarus entrance", "c": "Thebel corridor", "b": "fight (command wheel)"}
R = sys.argv[1] + "/"
print("| scene | win32 flips/s | win32 thread CPU ms/frame | win64 flips/s | win64 thread CPU ms/frame | win64 / win32 (CPU) |")
print("|---|---|---|---|---|---|")
for s in "adecb":
    out = []
    for plat in ("w32", "w64"):
        f = R + f"local-oh1-{plat}-{s}-turbo.flip.csv"
        if not os.path.exists(f):
            out.append(None)
            continue
        rows = flipio.load(f)
        win = flipstats.window_from_out(R + f"local-oh1-{plat}-{s}-turbo.out")
        rows = [r for r in rows if win[0] < r[0] <= win[1]] if win else rows
        wall = sum(r[2] for r in rows) / 1e9
        cpu = sum(r[3] for r in rows if r[3] != flipio.U64) / 1e9
        out.append((len(rows) / wall, cpu / len(rows) * 1e3))
    if all(out):
        print(f"| {names[s]} | {out[0][0]:.0f} | {out[0][1]:.2f} | {out[1][0]:.0f} | {out[1][1]:.2f} | x{out[1][1]/out[0][1]:.2f} |")
