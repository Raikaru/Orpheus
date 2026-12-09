#!/usr/bin/env python3
"""Per-category INSTRUCTIONS and CYCLES per game frame from a `perf record` of a Linux run (an earlier batch; docs/p3/OVERHEAD.md).

    perfcat.py PERF.txt --bin p3pc-lx --trace FLIP.csv --out RUN.out [--window BENCH|a,b] [--thread TID] [--json F] [--top N]

PERF.txt is `perf script --ns -F tid,time,event,ip` of `perf record -e instructions:u -e cycles:u -c <period> -k CLOCK_MONOTONIC -p <pid>` (tools/p3/perf/perfrec.sh runs it
on the host beside a run). The window is the route's BENCH_START..BENCH_END flips of the run (their times from the P4PC_FLIP_TRACE csv, same clock: CLOCK_MONOTONIC). Every
sample of the game thread (the thread with most samples unless --thread) is resolved with llvm-symbolizer --inlines (profcat.py's rules), so a sample inside an inlined
helper counts for the helper. The period gives instructions and cycles per frame; IPC per category = instructions / cycles.
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flipio  # noqa: E402
import profcat  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("perf")
    ap.add_argument("--bin", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--window", default="BENCH")
    ap.add_argument("--period", type=int, default=0, help="the -c period of the record (read from the file name `.pNNN.` if omitted)")
    ap.add_argument("--thread", type=int, default=0)
    ap.add_argument("--json")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--base", help="PIE: load base (hex) of the executable at record time; unset = the ELF is not PIE")
    a = ap.parse_args()

    txt = open(a.out, errors="replace").read()
    if a.window == "BENCH":
        x = re.search(r"flip=(\d+) BENCH_START", txt)
        y = re.search(r"flip=(\d+) BENCH_END", txt)
        if not (x and y):
            print("no BENCH markers in", a.out, file=sys.stderr)
            return 1
        win = (int(x.group(1)), int(y.group(1)))
    else:
        win = tuple(int(v) for v in a.window.split(","))
    flips = {r[0]: r[1] for r in flipio.load(a.trace)}
    t0, t1 = flips.get(win[0]), flips.get(win[1])
    if t0 is None or t1 is None:
        print("window flips not in the trace", win, file=sys.stderr)
        return 1
    period = a.period
    if not period:
        m = re.search(r"\.p(\d+)\.", os.path.basename(a.perf))
        period = int(m.group(1)) if m else 250000

    rows = []
    cnt = collections.Counter()
    only = a.thread
    import gzip
    opened = gzip.open(a.perf, "rt", errors="replace") if a.perf.endswith(".gz") else open(a.perf, errors="replace")
    for line in opened:
        p = line.split()
        if len(p) < 4:
            continue
        try:
            tid = int(p[0])
        except ValueError:
            continue
        cnt[tid] += 1
        if only and tid != only:
            continue
        sec, _, ns = p[1].rstrip(":").partition(".")
        t = int(sec) * 1000000000 + int((ns + "000000000")[:9])
        rows.append((tid, t, p[2].rstrip(":"), int(p[3], 16), p[4].strip("()") if len(p) > 4 else ""))
    if not rows:
        print("no perf samples parsed", file=sys.stderr)
        return 1
    tid = a.thread or cnt.most_common(1)[0][0]
    print(f"threads by samples: {cnt.most_common(6)}; game thread {tid}")
    sel = [(t, ev, ip, dso) for (th, t, ev, ip, dso) in rows if th == tid and t0 < t <= t1]
    frames = win[1] - win[0]
    pcs = {ip for _, _, ip, _ in sel}
    rel = int(a.base, 16) if a.base else None
    sym = profcat.sym_rows(a.bin, pcs, rel)
    cat_ins = collections.Counter()
    cat_cyc = collections.Counter()
    bysym = collections.defaultdict(collections.Counter)
    for t, ev, ip, dso in sel:
        fr = sym.get(ip, [])
        # samples in libraries (the GL driver, libc) have no symbols in the exe: unresolved pcs are outside the exe's text
        cat = profcat.categorize(fr, None) if fr and fr[0][0] not in ("??", "") else profcat.lib_category(dso)
        name = (fr[0][0] + " <- " + fr[-1][0]) if len(fr) > 1 and fr[0][0] != fr[-1][0] else (fr[-1][0] if fr else hex(ip))
        if ev.startswith("instructions"):
            cat_ins[cat] += 1
            bysym[cat][name] += 1
        else:
            cat_cyc[cat] += 1
    tot_i = sum(cat_ins.values())
    tot_c = sum(cat_cyc.values())
    print(f"{a.out}: window flips {win} ({frames} frames, {(t1-t0)/1e9:.1f} s), game thread samples: instructions {tot_i}, cycles {tot_c}, period {period}")
    print(f"  per frame: {tot_i*period/frames/1e6:.3f} M instructions, {tot_c*period/frames/1e6:.3f} M cycles, IPC {tot_i/tot_c if tot_c else float('nan'):.2f}")
    out = []
    for cat, c in cat_ins.most_common():
        i_pf = c * period / frames / 1e6
        c_pf = cat_cyc.get(cat, 0) * period / frames / 1e6
        out.append({"category": cat, "instr_per_frame_M": i_pf, "cycles_per_frame_M": c_pf, "share_instr": c / tot_i, "ipc": (c / cat_cyc[cat]) if cat_cyc.get(cat) else None})
        print(f"  {cat:30s} {i_pf:8.3f} M instr/frame {100.0*c/tot_i:5.1f}%   {c_pf:8.3f} M cycles/frame   IPC {(c/cat_cyc[cat]) if cat_cyc.get(cat) else float('nan'):.2f}")
        for name, k in bysym[cat].most_common(a.top):
            print(f"        {k*period/frames/1e3:9.1f} k instr/frame  {name}")
    if a.json:
        json.dump({"window": win, "frames": frames, "period": period, "instr_per_frame_M": tot_i * period / frames / 1e6,
                   "cycles_per_frame_M": tot_c * period / frames / 1e6, "categories": out,
                   "symbols": {c: bysym[c].most_common(40) for c in bysym}}, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
