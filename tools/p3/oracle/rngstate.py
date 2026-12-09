#!/usr/bin/env python3
"""rngstate.py: the game's random-number generators out of a retail savestate or an Orpheus RAM dump, as the snapshot file the port's `rngload` step reads, plus the simulation of the
two generators (to move a snapshot by whole draws and to check a draw trace).

    rngstate.py read  STATE|DUMP [-o FILE]            decode the generators (prints a summary; -o writes the `rngload` file)
    rngstate.py advance FILE -o OUT [--rp N] [--eff M]  the same snapshot N RpRandom draws and M effMiscRand draws later (negative: earlier: both generators are invertible)
    rngstate.py check STATE TRACE [--kind rp|eff]     run the generator from STATE's words and compare with the `ret v0=` values of a p4hook `--call-trace 00488f30` (rp) / `00357fd0` (eff) file
    rngstate.py trace TRACE [--from F] [--to F]       the draws of a call trace: per vsync frame the number of calls (and the callers `ra`)
    rngstate.py roll STATE RP EFF DCR [-o FILE]       the snapshot immediately before the first battle roll (datCalcRand) of a retail fight: savestate + the three call traces
    rngstate.py locate STATE|FILE.rng TRACE [--kind rp|eff]  which draw of the trace is the snapshot's next one (how many draws the savestate had consumed)

The generators (decomp src/rw/rprandom.c, src/Graphics/Effect/effMisc.c, src/Main/Battle/Data/datCalc.c):
 * RpRandom: RpRandomGlobals {state, jptr, kptr, end} at rwGlobals + *iGpffffba88 (state: 31 words); a draw does  state[j] += state[k]; r = state[j] >> 1; j++; then the wrap rule below.
   Drawn once per game frame even when idle (kwlnRootUpdateShowRasterTask), by the field (Tartarus floors, encounters), by the result screens (drops) and by effects of the panels.
 * effMiscRand: four words x0..x3 at 0x00957bf0; r = ((x1 << 2) | (x0 >> 30)) ^ ((x3 << 1) | (x2 >> 31)); x = (r, x0, x1, x2). datCalcRand (every battle roll) and every particle emitter draw from it.
 * datCalcRand(100) rerolls a percent that is within 3 of the previous one (sPrevPercentRand, 0x007ce510).
 * RpRandomSeedMT: 624 words at 0x0095d410, index at 0x007cdbc4 (nothing in a fight reads it; saved anyway).
The file format is documented at the loader (src/platform/pad/input_script.c, "rngload").
"""
import os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2s
import state_diff

F = p2s.F
A_EFF = 0x00957bf0
A_PREV = 0x007ce510
A_MT = 0x0095d410
A_MTI = 0x007cdbc4
M32 = 0xffffffff
N = 31


def read(r):
    """the generators of a Ram image -> dict (rp words / j / k, eff x[4], prev, mt, mti, frame)"""
    g = state_diff.rng(r)
    if not g.get("ok"):
        raise SystemExit("RpRandomGlobals not found: %r" % (g,))
    return {"rp": list(g["words"]), "rpj": g["j"], "rpk": g["k"],
            "eff": list(struct.unpack_from("<4I", r.d, A_EFF)), "prev": r.u32(A_PREV),
            "mt": list(struct.unpack_from("<624I", r.d, A_MT)), "mti": r.u32(A_MTI), "frame": r.u32(F.sym("gFrameCount"))}


def write(s, path, comment=""):
    with open(path, "w", newline="\n") as f:
        f.write("# rngload snapshot (tools/p3/oracle/rngstate.py)%s\n" % ((": " + comment) if comment else ""))
        f.write("rp %s\n" % " ".join("%08x" % w for w in s["rp"]))
        f.write("rpj %d\nrpk %d\n" % (s["rpj"], s["rpk"]))
        if s.get("eff"):
            f.write("eff %s\n" % " ".join("%08x" % w for w in s["eff"]))
        if "prev" in s:
            f.write("prev %x\n" % s["prev"])
        if s.get("mt"):
            f.write("mti %d\n" % s["mti"])
            for i in range(0, 624, 48):
                f.write("mt %s\n" % " ".join("%08x" % w for w in s["mt"][i:i + 48]))
        f.write("frame %d\n" % s.get("frame", 0))


def load(path):
    s = {"mt": []}
    for ln in open(path):
        t = ln.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] in ("rp", "eff", "mt"):
            s.setdefault(t[0], []) if t[0] != "mt" else None
            vals = [int(x, 16) for x in t[1:]]
            s[t[0]] = (s.get(t[0], []) + vals) if t[0] == "mt" else vals
        elif t[0] in ("rpj", "rpk", "mti", "frame"):
            s[t[0]] = int(t[1], 0)
        elif t[0] == "prev":
            s["prev"] = int(t[1], 16)
    return s


# ---- RpRandom: src/rw/rprandom.c RpRandom() (retail 0x00488f30)
def rp_draw(s):
    st, j, k = s["rp"], s["rpj"], s["rpk"]
    st[j] = (st[k] + st[j]) & M32
    r = st[j] >> 1
    j += 1
    if j >= N:
        j = 0
        k += 1
    else:
        k += 1
        if k >= N:
            k = 0
    s["rpj"], s["rpk"] = j, k
    return r


def rp_undo(s):
    """the inverse of one draw: returns the value that draw returned"""
    st, j, k = s["rp"], s["rpj"], s["rpk"]
    # after a draw: (j, k) = (j0 + 1, k0 + 1) with the wrap rules; j0 / k0 are found by stepping back (j0 = j - 1 mod N unless j == 0 -> N - 1; the same for k)
    j0 = (j - 1) % N
    k0 = (k - 1) % N
    st[j0] = (st[j0] - st[k0]) & M32
    s["rpj"], s["rpk"] = j0, k0
    return None


# ---- effMiscRand: src/Graphics/Effect/effMisc.c (retail 0x00357fd0)
def eff_draw(s):
    x0, x1, x2, x3 = s["eff"]
    r = (((x1 << 2) & M32) | ((x0 >> 30) & 3)) ^ (((x3 << 1) & M32) | ((x2 >> 31) & 1))
    s["eff"] = [r, x0, x1, x2]
    return r


def advance(s, rp=0, eff=0):
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in s.items()}
    if rp < 0:
        for _ in range(-rp):
            rp_undo(s)
    for _ in range(max(rp, 0)):
        rp_draw(s)
    if eff < 0:
        raise SystemExit("effMiscRand is not invertible (the shift drops the top bit of x3): take a snapshot earlier instead")
    for _ in range(eff):
        eff_draw(s)
    return s


# ---- p4hook --call-trace files
CALL = re.compile(r"^f\s*(\d+) #(\d+) draws=(\d+) ra=([0-9a-f]+) in ([0-9a-f ]*)")
RET = re.compile(r"^f\s*(\d+) #(\d+) ret v0=([0-9a-f]+)")


def parse_trace(path):
    """[(vsync frame, n, draws, ra, v0 or None)] of a --call-trace file"""
    calls, byn = [], {}
    for ln in open(path, errors="replace"):
        m = CALL.match(ln)
        if m:
            c = [int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4), 16), None, m.group(5).split()]
            calls.append(c)
            byn[c[1]] = c
            continue
        m = RET.match(ln)
        if m and int(m.group(2)) in byn:
            byn[int(m.group(2))][4] = int(m.group(3), 16)
    return calls


def cmd_read(a):
    r = p2s.Ram.load(a[0])
    s = read(r)
    print("rp j=%d k=%d words[0..3]=%s  eff=%s  prev=%d  mti=%d  frame=%d" % (s["rpj"], s["rpk"], " ".join("%08x" % w for w in s["rp"][:4]), " ".join("%08x" % w for w in s["eff"]), s["prev"], s["mti"], s["frame"]))
    if "-o" in a:
        write(s, a[a.index("-o") + 1], os.path.basename(a[0]))
        print("wrote", a[a.index("-o") + 1])


def cmd_advance(a):
    s = load(a[0])
    rp = int(a[a.index("--rp") + 1]) if "--rp" in a else 0
    eff = int(a[a.index("--eff") + 1]) if "--eff" in a else 0
    write(advance(s, rp, eff), a[a.index("-o") + 1], "%s advanced rp %+d eff %+d" % (os.path.basename(a[0]), rp, eff))


def cmd_check(a):
    kind = a[a.index("--kind") + 1] if "--kind" in a else "rp"
    s = read(p2s.Ram.load(a[0]))
    calls = parse_trace(a[1])
    ok = bad = 0
    first = None
    for c in calls:
        if c[4] is None:
            continue
        v = rp_draw(s) if kind == "rp" else eff_draw(s)
        if v == c[4]:
            ok += 1
        else:
            bad += 1
            first = first or (c[0], c[1], v, c[4])
            break
    print("%s: %d draws of the trace match the simulation%s" % (kind, ok, "; first mismatch (frame, call, simulated, retail) = %r" % (first,) if first else ""))
    return 1 if bad else 0


def locate(s, values, kind="rp", window=None):
    """how many draws of a trace (list of v0) the snapshot `s` has already consumed: the k whose value equals the snapshot's next draw (searched over the whole list unless `window`=(lo, hi))"""
    t = {kk: (list(v) if isinstance(v, list) else v) for kk, v in s.items()}
    nxt = rp_draw(t) if kind == "rp" else eff_draw(t)
    lo, hi = window or (0, len(values))
    hits = [k for k in range(lo, min(hi, len(values))) if values[k] == nxt]
    return hits


def cmd_locate(a):
    kind = a[a.index("--kind") + 1] if "--kind" in a else "rp"
    s = read(p2s.Ram.load(a[0])) if not a[0].endswith(".rng") else load(a[0])
    vals = [c[4] for c in parse_trace(a[1]) if c[4] is not None]
    hits = locate(s, vals, kind)
    print("%s: the snapshot's next draw is trace draw(s) %s of %d" % (kind, hits[:5], len(vals)))


def snapshot_before_first_roll(state, rp_trace, eff_trace, dcr_trace):
    """the generators as they stand immediately before the first datCalcRand call (retail `--call-trace 002ffbc0`) of the run that the savestate belongs to (taken before that call):
    effMiscRand advanced to the first draw whose caller is datCalcRand; RpRandom to the draws of every vsync up to the one of the first roll (the frame's idle draw comes first in its frame);
    sPrevPercentRand as in the savestate. Returns (snapshot, info string)"""
    import rngcmp
    snap = read(p2s.Ram.load(state)) if not state.endswith(".rng") else load(state)
    dcr = parse_trace(dcr_trace)
    if not dcr:
        raise SystemExit("no datCalcRand call in " + dcr_trace)
    v_first = dcr[0][0]
    eff = [c for c in parse_trace(eff_trace) if c[4] is not None]
    rp = [c for c in parse_trace(rp_trace) if c[4] is not None]
    k_e = locate(snap, [c[4] for c in eff], "eff")
    k_r = locate(snap, [c[4] for c in rp], "rp")
    if not k_e or not k_r:
        raise SystemExit("the savestate's next draws are not in the traces (eff %r rp %r)" % (k_e[:2], k_r[:2]))
    i_d = next(i for i, c in enumerate(eff) if rngcmp.fn_name(c[3]).startswith("datCalcRand"))
    t_r = sum(1 for c in rp if c[0] <= v_first)
    adv = advance(snap, rp=t_r - k_r[0], eff=i_d - k_e[0])
    return adv, "savestate next draws rp %d eff %d; first datCalcRand at vsync %d (eff draw %d, rp draws up to it %d) -> advance rp %+d eff %+d" % (k_r[0], k_e[0], v_first, i_d, t_r, t_r - k_r[0], i_d - k_e[0])


def cmd_roll(a):
    snap, info = snapshot_before_first_roll(a[0], a[1], a[2], a[3])
    print(info)
    if "-o" in a:
        write(snap, a[a.index("-o") + 1], info)


def cmd_trace(a):
    calls = parse_trace(a[0])
    lo = int(a[a.index("--from") + 1]) if "--from" in a else 0
    hi = int(a[a.index("--to") + 1]) if "--to" in a else 10 ** 9
    per = {}
    for c in calls:
        if lo <= c[0] <= hi:
            per.setdefault(c[0], []).append(c[3])
    for f in sorted(per):
        ras = {}
        for r in per[f]:
            ras[r] = ras.get(r, 0) + 1
        print("f%d: %d draws  %s" % (f, len(per[f]), " ".join("%08x*%d" % kv for kv in sorted(ras.items()))))


def main():
    a = sys.argv[1:]
    cmds = {"read": cmd_read, "advance": cmd_advance, "check": cmd_check, "trace": cmd_trace, "locate": cmd_locate, "roll": cmd_roll}
    if not a or a[0] not in cmds:
        print(__doc__)
        return 2
    return cmds[a[0]](a[1:]) or 0


if __name__ == "__main__":
    sys.exit(main())
