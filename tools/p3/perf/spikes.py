#!/usr/bin/env python3
"""What a slow frame was doing (an earlier batch; docs/p3/OVERHEAD.md): lay the run's measurement streams over each slow flip.

    spikes.py --trace FLIP.csv --out RUN.out [--gl GLHITCH.csv] [--min-ms 40] [--top 20] [--window a,b|BENCH] [--glskew-ns N] [--json F] [--cats] [--bin EXE --hz N]

Inputs (all on the clock of p4_os_now_ns; the game must have run with P4PC_FLIP_TRACE=<csv> and any of):
  P4PC_PROFILE_SPANS=1  (PROF-SPAN lines in RUN.out: heap.*, vfs.sectors / sce.read.sync / scecd.async.*, audio.*, sleep.*)
  P4PC_GL_HITCH_TRACE=<csv>  (--gl: compile_shader_api, link_program_api, tex_image_api, tex_subimage_api, buffer_*_api, draw_*_api, swap_window_api, flush/read_pixels/get_error/query_*)
  P4PC_PROFILE=<hz> P4PC_PROFILE_TIMESTAMPS=1  (PROF-AT + PROF lines: CPU samples; with --bin and --hz each sample's category is added to the frame)
For every flip whose frame time (wall, or wall - idle in a real-time run: the frame's own work) is over --min-ms, prints the interval, the game thread's CPU time over it
(a small CPU against a long frame = the thread WAITED: a read, a lock, the driver) and the overlap with each category of the streams (ms, game thread only for the spans),
then a ranking of the categories over all slow frames: total ms and the number of slow frames each was present in.
"""
import argparse
import collections
import json
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SPAN_CAT = [
    (r"^heap\.", "heap (public allocator)"),
    (r"^(vfs\.|sce\.read|scecd\.sync)", "file read (synchronous)"),
    (r"^scecd\.async", "file read (async submit/complete)"),
    (r"^audio\.(adx|adxi|rpc)", "audio decode / ADX RPC"),
    (r"^audio\.(mix|voice|stream|tick)", "audio mixer"),
    (r"^sleep\.", "sleep (host wait)"),
]
GL_CAT = [
    (r"compile_shader|link_program", "shader compile/link"),
    (r"tex_image|tex_subimage|copy_tex", "texture upload / copy"),
    (r"buffer_data|buffer_orphan|buffer_sub", "buffer upload"),
    (r"draw_", "GL draws (driver)"),
    (r"swap_window", "swap (present)"),
    (r"flush|read_pixels|get_error|query_|blit|clear", "GL sync / blit / clear"),
]


def cat_of(table, name):
    for pat, c in table:
        if re.search(pat, name):
            return c
    return "other (" + name + ")"


def merge(iv):
    iv = sorted(iv)
    out = []
    for a, b in iv:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def clip_sum(ivs, lo, hi):
    return sum(max(0, min(b, hi) - max(a, lo)) for a, b in ivs)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gl")
    ap.add_argument("--min-ms", type=float, default=40.0)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--window")
    ap.add_argument("--glskew-ns", type=int, default=0, help="add to the GL trace's clock (SDL's counter may be CLOCK_MONOTONIC_RAW on Linux)")
    ap.add_argument("--auto-skew", action="store_true", help="estimate the GL clock skew from the swap rows against the flips")
    ap.add_argument("--json")
    ap.add_argument("--realtime", action="store_true", help="judge a frame by wall - idle")
    ap.add_argument("--bin")
    ap.add_argument("--hz", type=float, default=0)
    a = ap.parse_args()

    import flipio
    rows = flipio.load(a.trace)
    win = None
    if a.window:
        if a.window == "BENCH":
            txt = open(a.out, errors="replace").read()
            x = re.search(r"flip=(\d+) BENCH_START", txt)
            y = re.search(r"flip=(\d+) BENCH_END", txt)
            if x and y:
                win = (int(x.group(1)), int(y.group(1)))
        else:
            win = tuple(int(v) for v in a.window.split(","))
    if win:
        rows = [r for r in rows if win[0] < r[0] <= win[1]]

    spans = collections.defaultdict(list)       # thread -> [(start, end, op)]
    hits = collections.Counter()
    samples = []
    pend_at = None
    for line in open(a.out, errors="replace"):
        if line.startswith("PROF-SPAN "):
            p = line.rstrip("\n").split(" ", 8)
            if len(p) >= 5:
                try:
                    spans[p[3]].append((int(p[1]), int(p[2]), p[4]))
                    hits[p[3] + ":" + p[4].split(".")[0]] += 1
                except ValueError:
                    pass
        elif line.startswith("PROF-AT "):
            try:
                pend_at = int(line.split()[1])
            except ValueError:
                pend_at = None
        elif line.startswith("PROF ") and pend_at is not None:
            p = line.split()
            try:
                samples.append((pend_at, int(p[1], 16)))
            except (ValueError, IndexError):
                pass
            pend_at = None
    # the game thread = the thread with the heap spans (else the busiest one)
    game = None
    cnt = collections.Counter()
    for th, lst in spans.items():
        cnt[th] = sum(1 for s in lst if s[2].startswith(("heap.", "vfs.", "sce.", "scecd.")))
    if cnt:
        game = cnt.most_common(1)[0][0]
    gl = []
    if a.gl and os.path.exists(a.gl):
        with open(a.gl) as f:
            next(f)
            for line in f:
                p = line.strip().split(",")
                if len(p) >= 3:
                    try:
                        gl.append((int(p[1]), int(p[1]) + int(p[2]), p[0]))
                    except ValueError:
                        pass
    skew = a.glskew_ns
    if gl and a.auto_skew:
        sw = [e for (s, e, k) in gl if k == "swap_window_api"]
        fl = [r[1] for r in rows]
        if sw and fl:
            import bisect
            fl_sorted = sorted(fl)
            diffs = []
            for e in sw[:2000]:
                i = bisect.bisect_left(fl_sorted, e)
                best = min((fl_sorted[j] - e for j in (i - 1, i) if 0 <= j < len(fl_sorted)), key=abs, default=None)
                if best is not None:
                    diffs.append(best)
            diffs.sort()
            if diffs:
                skew = diffs[len(diffs) // 2]
                print(f"# GL clock skew estimated from {len(diffs)} swaps: {skew/1e6:.3f} ms (flip - swap end, median)")
    gl = [(s + skew, e + skew, k) for s, e, k in gl]

    sym = None
    if a.bin and samples and a.hz:
        import profcat
        # modules from the out file
        mods = []
        for line in open(a.out, errors="replace"):
            if line.startswith("MOD "):
                _, b, s, n = line.rstrip("\n").split(" ", 3)
                mods.append((int(b, 16), int(s, 16), n))
        exe = [m for m in set(mods) if re.search(r"p3pc|p4pc", os.path.basename(m[2].replace("\\", "/")).lower())]
        exe = sorted(exe)[0] if exe else None
        pcs = {pc for _, pc in samples if exe and exe[0] <= pc < exe[0] + exe[1]}
        rel = exe[0] if (exe and a.bin.lower().endswith(".exe")) else None
        sym = (profcat.sym_rows(a.bin, pcs, rel), mods, exe)

    def sample_cat(pc):
        symrows, mods, exe = sym
        for b, s, n in mods:
            if b <= pc < b + s and (exe is None or b != exe[0]):
                return profcat.categorize(None, os.path.basename(n.replace("\\", "/")))
        return profcat.categorize(symrows.get(pc, []), None)

    # per-flip analysis
    med = sorted(r[2] - (r[4] if a.realtime else 0) for r in rows)[len(rows) // 2] if rows else 0
    slow = []
    for r in rows:
        flip, now, wall, cpu, idle = r
        t = wall - (idle if a.realtime else 0)
        if t / 1e6 >= a.min_ms:
            slow.append((t, r))
    slow.sort(key=lambda x: -x[0])
    totals = collections.Counter()
    present = collections.Counter()
    report = []
    print(f"{len(rows)} flips in the window, median frame {med/1e6:.2f} ms, {len(slow)} over {a.min_ms:g} ms; game thread of the spans: {game}")
    for t, r in slow[: a.top]:
        flip, now, wall, cpu, idle = r
        lo, hi = now - wall, now
        cats = collections.Counter()
        if game is not None:
            by = collections.defaultdict(list)
            for s, e, op in spans[game]:
                if e > lo and s < hi:
                    by[cat_of(SPAN_CAT, op)].append((max(s, lo), min(e, hi)))
            for c, iv in by.items():
                cats[c] += clip_sum(merge(iv), lo, hi)
        byg = collections.defaultdict(list)
        for s, e, k in gl:
            if e > lo and s < hi:
                byg[cat_of(GL_CAT, k)].append((max(s, lo), min(e, hi)))
        for c, iv in byg.items():
            cats["GL: " + c] += clip_sum(merge(iv), lo, hi)
        for th, lst in spans.items():
            if th == game:
                continue
            iv = [(max(s, lo), min(e, hi)) for s, e, op in lst if e > lo and s < hi and op.startswith("audio.mix.chunk")]
            if iv:
                cats["audio thread: mixer (other thread)"] += clip_sum(merge(iv), lo, hi)
        if sym is not None:
            sc = collections.Counter()
            for at, pc in samples:
                if lo < at <= hi:
                    sc[sample_cat(pc)] += 1
            for c, k in sc.items():
                cats["CPU samples: " + c] += int(k * 1e9 / a.hz)
        cpu_ms = cpu / 1e6 if cpu != (1 << 64) - 1 else float("nan")
        line = f"flip {flip:8d}  frame {t/1e6:7.1f} ms (wall {wall/1e6:.1f}, idle {idle/1e6:.1f}, game-thread CPU {cpu_ms:.1f} ms): "
        line += ", ".join(f"{c} {v/1e6:.1f}" for c, v in cats.most_common(9) if v >= 300000) or "(no stream overlaps)"
        print(line)
        report.append({"flip": flip, "frame_ms": t / 1e6, "wall_ms": wall / 1e6, "cpu_ms": cpu_ms, "idle_ms": idle / 1e6, "cats_ms": {c: v / 1e6 for c, v in cats.items()}})
        for c, v in cats.items():
            totals[c] += v
            if v >= 300000:
                present[c] += 1
    if report:
        print("\nover the", len(report), "worst slow frames: category, total ms, frames it was >= 0.3 ms in")
        for c, v in totals.most_common(20):
            print(f"  {c:50s} {v/1e6:9.1f} ms  {present[c]:3d} frames")
    if a.json:
        json.dump({"median_ms": med / 1e6, "n": len(rows), "slow": len(slow), "report": report}, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
