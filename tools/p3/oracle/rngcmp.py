#!/usr/bin/env python3
"""rngcmp.py: the draws of the two generators, retail against the port, from a common start (the `rngload` moment).

    rngcmp.py --retail-rp TRACE --retail-eff TRACE --port OUT --snap SNAPSHOT.rng [--retail-start VSYNC] [--port-start FLIP] [--frames N]

RETAIL: p4hook `--call-trace 00488f30:RP --call-trace 00357fd0:EFF` (RpRandom, effMiscRand: one record per call with the vsync frame, the caller `ra` and the value `v0`), the savestate's run clock.
PORT: the stderr of a run with `rnglog 1` (P4PC_LOG_RNG): `p4pc: RngDraw n value flip=f` and `p4pc: EffRng n value flip=f`, the `[input_script] rngload ...: flip=P` line.
A game frame is 2 vsyncs and one flip: retail frame V belongs to game frame (V - retail_start) // 2 after the start, port flip F to F - port_start. Every draw of a generator is listed in order
on both sides; the comparison says where the two value streams part (the first draw whose value differs, with the retail caller and the frames of both sides), and the per-game-frame draw counts
side by side up to the first difference of the counts (a stream that is shifted by one draw has the same values, later). The streams are generated from the same state, so equal values at equal
indices mean "the same consumers drew in the same order"; a difference of counts in a frame is a consumer that drew more (or fewer) times, named by the retail `ra`.
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rngstate, oracle_cfg, bisect

_SYMS = None


def fn_name(ra):
    """the decomp's function that contains the retail address `ra` (config/symbol_addrs.txt, type:func), as name+offset"""
    global _SYMS
    if _SYMS is None:
        syms = []
        try:
            path = os.path.join(oracle_cfg.get("decomp"), "config", "symbol_addrs.txt")
            for ln in open(path, errors="replace"):
                m = re.match(r"(\w+)\s*=\s*0x([0-9A-Fa-f]+);.*type:func", ln)
                if m:
                    syms.append((int(m.group(2), 16), m.group(1)))
        except (OSError, SystemExit):
            pass
        try:   # names the decomp gave later (config/name_sources.txt: `NAME ADDR source evidence`): a func_XXXXXXXX of symbol_addrs.txt is shown by it
            names = {}
            for ln in open(os.path.join(oracle_cfg.get("decomp"), "config", "name_sources.txt"), errors="replace"):
                t = ln.split()
                if len(t) >= 2 and re.fullmatch(r"[0-9a-f]{8}", t[1]):
                    names[int(t[1], 16)] = t[0]
            syms = [(a, names.get(a, n)) for a, n in syms]
        except (OSError, SystemExit):
            pass
        syms.sort()
        _SYMS = (syms, [x[0] for x in syms])
    syms, keys = _SYMS
    i = bisect.bisect_right(keys, ra) - 1
    return "%s+0x%x" % (syms[i][1], ra - syms[i][0]) if i >= 0 else "?"


def port_draws(path, kind):
    """[(flip, value)] of `RngDraw` / `EffRng` lines after the rngload line (the first rngload line is the start), plus the start flip"""
    pat = re.compile(r"p4pc: %s (\d+) ([0-9a-f]{8}) flip=(\d+)" % kind)
    start = None
    out = []
    for ln in open(path, errors="replace"):
        if start is None:
            m = re.search(r"\[input_script\] rngload .*?flip=(\d+)", ln)
            if m:
                start = int(m.group(1))
            continue
        m = pat.search(ln)
        if m:
            out.append((int(m.group(3)), int(m.group(2), 16)))
    return start, out


def retail_draws(path):
    return [(c[0], c[4], c[3]) for c in rngstate.parse_trace(path) if c[4] is not None]


def per_frame(draws, origin, step, frames):
    cnt = [0] * frames
    for d in draws:
        k = (d[0] - origin) // step
        if 0 <= k < frames:
            cnt[k] += 1
    return cnt


def compare(kind, retail, port, rstart, pstart, frames, skip=None):
    """retail: [(vsync, value, ra)], port: [(flip, value)] -> report lines. skip: how many draws of the retail list the loaded snapshot had consumed (rngstate.py locate); else the draws from vsync rstart on"""
    r = retail[skip:] if skip is not None else [d for d in retail if d[0] >= rstart]
    if skip is not None and r:
        rstart = r[0][0] - (r[0][0] - rstart) % 2 if rstart is not None else r[0][0]
    out = []
    n = min(len(r), len(port))
    first = None
    for i in range(n):
        if r[i][1] != port[i][1]:
            first = i
            break
    out.append("%s: retail %d draws, port %d draws after the start; equal values at the same index: %d of %d%s" % (kind, len(r), len(port), first if first is not None else n, n, "" if first is None else "; FIRST DIFFERENCE at draw %d" % first))
    rc = per_frame(r, rstart, 2, frames)
    pc = per_frame([(d[0], d[1]) for d in port], pstart, 1, frames)
    first_c = next((k for k in range(frames) if rc[k] != pc[k]), None)
    out.append("%s: per game frame draw counts equal for the first %s frames" % (kind, first_c if first_c is not None else "all %d" % frames))
    if first_c is not None:
        lo = max(0, first_c - 2)
        out.append("   frame : retail port (counts)  %s" % " | ".join("%d: %d %d" % (k, rc[k], pc[k]) for k in range(lo, min(frames, first_c + 8))))
    if first is not None:
        lo = max(0, first - 3)
        for i in range(lo, min(n, first + 4)):
            out.append("   draw %d: retail f%d %08x ra=%08x (%s) | port flip %d %08x %s" % (i, r[i][0], r[i][1], r[i][2], fn_name(r[i][2]), port[i][0], port[i][1], "<--" if i == first else ""))
        if first < len(r):
            f_r = (r[first][0] - rstart) // 2
            out.append("   the first differing draw is in game frame %d after the start (retail vsync %d, port flip %d); retail caller of that draw: %08x (%s)" % (f_r, r[first][0], port[first][0], r[first][2], fn_name(r[first][2])))
    # callers of the retail draws per game frame up to the first count difference
    return out, rc, pc


def main():
    a = sys.argv[1:]
    def opt(name, default=None):
        return a[a.index(name) + 1] if name in a else default
    if not a or "-h" in a:
        print(__doc__)
        return 2
    frames = int(opt("--frames", "400"))
    rstart = int(opt("--retail-start", "0"))
    port = opt("--port")
    rc = 0
    for kind, rflag, pkind in (("RpRandom", "--retail-rp", "RngDraw"), ("effMiscRand", "--retail-eff", "EffRng")):
        if opt(rflag) is None:
            continue
        pstart, pd = port_draws(port, pkind)
        if opt("--port-start"):
            pstart = int(opt("--port-start"))
        if pstart is None:
            print("no `rngload` line in", port)
            return 2
        skip = None
        if opt("--snap"):
            snap = rngstate.load(opt("--snap"))
            rv = [d[1] for d in retail_draws(opt(rflag))]
            hits = rngstate.locate(snap, rv, "rp" if kind == "RpRandom" else "eff")
            if not hits:
                print("%s: the snapshot's next draw is not in the retail trace" % kind)
                continue
            skip = hits[0]
        lines, _, _ = compare(kind, retail_draws(opt(rflag)), pd, rstart, pstart, frames, skip)
        print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
