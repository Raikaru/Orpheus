#!/usr/bin/env python3
"""The census table of perfcat.py's --json outputs: categories x scenes (M instructions per frame of the game thread, game-owned = outside the GL driver / system libraries)."""
import json
import sys

LIB = "system libraries / GL driver"
LIB2 = "GL driver / system libraries"
LIBS = ("GL driver + libraries (dso not recorded)", "GL driver (JIT code, anonymous)", "GL driver / system libraries", "libc / libm (memcpy, memset, math)", "SDL", "FFmpeg")


def main():
    scenes = []
    for arg in sys.argv[1:]:
        name, path = arg.split("=", 1)
        scenes.append((name, json.load(open(path))))
    cats = []
    for _, d in scenes:
        for c in d["categories"]:
            if c["category"] not in cats and c["category"] not in (LIB, LIB2) + LIBS:
                cats.append(c["category"])
    own_total = {}
    for n, d in scenes:
        own_total[n] = sum(c["instr_per_frame_M"] for c in d["categories"] if c["category"] not in (LIB, LIB2) + LIBS)
    print("| category (game thread, instructions per frame, millions) | " + " | ".join(n for n, _ in scenes) + " |")
    print("|---|" + "---|" * len(scenes))
    order = sorted(cats, key=lambda c: -sum(next((x["instr_per_frame_M"] for x in d["categories"] if x["category"] == c), 0) for _, d in scenes))
    for c in order:
        cells = []
        for n, d in scenes:
            v = next((x["instr_per_frame_M"] for x in d["categories"] if x["category"] == c), 0.0)
            cells.append(f"{v:.3f} ({100*v/own_total[n]:.0f}%)")
        print(f"| {c} | " + " | ".join(cells) + " |")
    print("| **game-owned total** | " + " | ".join(f"**{own_total[n]:.2f}**" for n, _ in scenes) + " |")
    libs = []
    for _, d in scenes:
        for c in d["categories"]:
            if c["category"] in (LIB, LIB2) + LIBS and c["category"] not in libs:
                libs.append(c["category"])
    for lc in libs:
        print(f"| {lc} (not the game's: llvmpipe / libc here) | " + " | ".join(f"{next((x['instr_per_frame_M'] for x in d['categories'] if x['category'] == lc), 0.0):.2f}" for n, d in scenes) + " |")
    print("| IPC of the game thread (Zen 5) | " + " | ".join(f"{d['instr_per_frame_M']/d['cycles_per_frame_M']:.2f}" for n, d in scenes) + " |")


main()
