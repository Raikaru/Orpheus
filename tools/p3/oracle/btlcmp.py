#!/usr/bin/env python3
"""btlcmp.py: one fight, retail against the port, from the aligned RNG start (docs/p3/ORACLE.md "RNG-aligned battle comparison").

    btlcmp.py --retail-dcr TRACE --retail-tty TTY.txt --port OUT [--retail-states 'GLOB' --port-dumps 'GLOB'] [--max-rolls N] [--port-bin P3PC]

RETAIL: a p4hook run with `--call-trace 002ffbc0:TRACE` (datCalcRand: a0 = max, v0 = the roll, ra = the battle function that rolled) and the pfdecode'd printf trace (TTY.txt: the wheel opens with `ATTACK : ON`).
PORT: the stderr of a run of a btlroute.py route (rnglog 1, rngarm): the `rngload ... (armed ...): flip=F0` line, `DatRand max value eff=n flip=f` for every battle roll, `[fN] ATTACK : ON`.
The two sequences of rolls start from the same generator state (the snapshot loads immediately before the first roll), so on equal logic they are equal roll for roll: same max, same value; the report
says where they part (the first roll with another max: the battle code made a different decision; the first with the same max and another value: the effect generator stood elsewhere, i.e. an effect
drew another number of times in between: `eff=` on the port side, the retail eff trace's draw index on the other, name the gap) and the game frames of every wheel (retail vsync / 2 since the first
roll, port flips since F0). Checkpoint states: `--retail-states` / `--port-dumps` are lists of savestate / dump files in the order of the fight's wheels and the end; each pair is diffed with btl_state.py.
"""
import glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rngstate, rngcmp, btl_state, p2s, hostsym


def port_rolls(path):
    f0 = None
    rolls = []
    wheels = []
    for ln in open(path, errors="replace"):
        m = re.search(r"\[input_script\] rngload \(armed.*?flip=(\d+)", ln)
        if m and f0 is None:
            f0 = int(m.group(1))
        m = re.search(r"p4pc: DatRand (\d+) (\d+) (?:(-?\d+) )?eff=(\d+) flip=(\d+)(?: caller=([0-9a-f]+))?", ln)
        if m:
            rolls.append((int(m.group(5)), int(m.group(1)), int(m.group(2)), int(m.group(4)), int(m.group(3)) if m.group(3) else -1, int(m.group(6), 16) if m.group(6) else 0))
        m = re.match(r"\[f(\d+)\] ATTACK : ON", ln)
        if m:
            wheels.append(int(m.group(1)))
    return f0, rolls, wheels


def retail_rolls(path):
    return [(c[0], int(c[5][0], 16), c[4], c[3]) for c in rngstate.parse_trace(path) if c[4] is not None]


def retail_wheels(tty):
    out = []
    for ln in open(tty, errors="replace"):
        m = re.match(r"f\s*(\d+) ra=\w+ 'ATTACK : ON'", ln)
        if m:
            out.append(int(m.group(1)))
    return out


def main():
    a = sys.argv[1:]
    if not a or "-h" in a or "--help" in a:
        print(__doc__)
        return 2

    def opt(n, d=None):
        return a[a.index(n) + 1] if n in a else d
    hs = hostsym.HostSyms(opt("--port-bin")) if opt("--port-bin") else None
    rr = retail_rolls(opt("--retail-dcr"))
    f0, pr, pw = port_rolls(opt("--port"))
    rw = retail_wheels(opt("--retail-tty")) if opt("--retail-tty") else []
    if f0 is None:
        print("no armed rngload in the port log")
        return 2
    v0 = rr[0][0]
    print("retail: %d rolls, first at vsync %d; port: %d rolls, rngload at flip %d, first roll at flip %d" % (len(rr), v0, len(pr), f0, pr[0][0] if pr else -1))
    n = min(len(rr), len(pr), int(opt("--max-rolls", "100000")))
    same_max = same_val = 0
    first_max = first_val = None
    for i in range(n):
        if rr[i][1] == pr[i][1]:
            same_max += 1
            if rr[i][2] == (pr[i][4] if pr[i][4] >= 0 else pr[i][2]):
                same_val += 1
            elif first_val is None:
                first_val = i
        elif first_max is None:
            first_max = i
            break
    print("rolls compared %d: same max and value %d; first roll with another VALUE (same max): %s; first with another MAX: %s" % (n, same_val, first_val, first_max))

    def show(i, tag):
        lo = max(0, i - 3)
        for j in range(lo, min(n if i is not None else 0, i + 3, len(rr), len(pr))):
            print("   roll %d: retail vsync %d (game frame %d) max %d -> %d  %s | port flip %d (frame %d) max %d -> %d%s eff=%d %s %s" % (
                j, rr[j][0], (rr[j][0] - v0) // 2, rr[j][1], rr[j][2], rngcmp.fn_name(rr[j][3]), pr[j][0], pr[j][0] - f0, pr[j][1], pr[j][2],
                (" (retail's %d injected)" % pr[j][4]) if pr[j][4] >= 0 and pr[j][4] != pr[j][2] else "", pr[j][3], hs.name(pr[j][5]) if hs and pr[j][5] else "", "<-- " + tag if j == i else ""))
    if first_val is not None:
        show(first_val, "first value difference")
    if first_max is not None:
        show(first_max, "first max difference")
    print("wheels (game frames since the first roll): retail %s | port %s" % ([(w - v0) // 2 for w in rw], [w - f0 for w in pw]))
    if opt("--retail-states") and opt("--port-dumps"):
        rs, pdump = sorted(glob.glob(opt("--retail-states"))), sorted(glob.glob(opt("--port-dumps")))
        for x, y in zip(rs, pdump):
            ls = btl_state.diff(p2s.Ram.load(x), p2s.Ram.load(y), "retail", "port")
            print("%s | %s: %s" % (os.path.basename(x), os.path.basename(y), "equal" if not ls else "; ".join(ls[:6])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
