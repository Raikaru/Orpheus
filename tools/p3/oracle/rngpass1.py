#!/usr/bin/env python3
"""rngpass1.py: where the port's floor build and enemy placement draws fall, from a run of routes/pass1.route (rnglog on), against retail's, so that two `rngload`s (stage A: before the Tartarus
floor is built, stage B: before its enemies are placed) make the port build retail's floor with retail's enemies.

    rngpass1.py PORT.out RETAIL_RP_TRACE STATE_A STATE_B [--out PREFIX]

Retail (p4hook `--call-trace 00488f30:RP`, savestates taken before the two events): the floor builder (K_FldDungeon_PlaceRoomsFrom / K_FldDungeon_GenerateLayout, ~9,500 draws in one game frame) starts at retail draw index b_r, the enemy
placement (K_FldDungeon_PlaceTeleportPad, K_Encount_*) at e_r; a savestate's `rngstate.py locate` gives the index of its next draw. Port: a `wait proc=init_village` / `wait proc=dng_floor_init` poll at flip F is where the
`rngload` would go (the pad poll precedes the game's draws of that flip); the m draws between that poll and the burst are the port's own (idle draws, one per game frame), so the state to load is retail's
at draw index b_r - m (stage A) / e_r - m (stage B). Prints m and writes PREFIX_A.rng / PREFIX_B.rng (RpRandom words only: the floor and the placement do not draw from effMiscRand).
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rngstate, rngcmp, p2s


def port_log(path):
    lines = open(path, errors="replace").read().splitlines()
    draws = []   # (line no, n, value, flip)
    polls = {}   # proc name -> line no of the completion of its wait
    for i, ln in enumerate(lines):
        m = re.search(r"p4pc: RngDraw (\d+) ([0-9a-f]{8}) flip=(\d+)", ln)
        if m:
            draws.append((i, int(m.group(1)), int(m.group(2), 16), int(m.group(3))))
            continue
        m = re.search(r"\[input_script\] line \d+ ok flip=(\d+) waited=\d+: (?:wait|talk) .*?proc=(\w+)", ln)
        if m:
            polls[m.group(2)] = (i, int(m.group(1)))
    return draws, polls


def burst_after(draws, line, min_per_flip):
    """the first flip after `line` with at least min_per_flip RpRandom draws: (index into draws of its first draw, number of draws between the poll and it)"""
    per = {}
    for k, d in enumerate(draws):
        if d[0] > line:
            per.setdefault(d[3], []).append(k)
    for f in sorted(per):
        if len(per[f]) >= min_per_flip:
            first = per[f][0]
            before = sum(1 for d in draws if d[0] > line) - sum(1 for d in draws[first:])
            return first, before, f
    return None


def retail_bursts(trace):
    c = [x for x in rngstate.parse_trace(trace) if x[4] is not None]
    a = b = None
    for i, x in enumerate(c):
        n = rngcmp.fn_name(x[3]).split("+")[0]
        if a is None and n in ("K_FldDungeon_PlaceRoomsFrom", "K_FldDungeon_GenerateLayout"):
            a = i
        if b is None and n in ("K_FldDungeon_PlaceTeleportPad", "K_Encount_PickWeightedObjectEntry", "K_Encount_PickEnemyEncounter"):
            b = i
    return c, a, b


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        print(__doc__)
        return 2
    out = a[a.index("--out") + 1] if "--out" in a else None
    draws, polls = port_log(a[0])
    c, b_r, e_r = retail_bursts(a[1])
    vals = [x[4] for x in c]
    res = {}
    for stage, proc, min_n, bidx, st in (("A", "init_village", 100, b_r, a[2]), ("B", "dng_floor_init", 10, e_r, a[3])):
        if proc not in polls:
            print("stage %s: no `wait proc=%s` in the port log" % (stage, proc))
            continue
        line, flip = polls[proc]
        r = burst_after(draws, line, min_n)
        if r is None:
            print("stage %s: no burst of %d draws after the poll" % (stage, min_n))
            continue
        first, m, bf = r
        m += 1   # the burst's own flip begins with the frame's idle draw (retail: draw b_r - 1 is func_00199140 too), which precedes the burst
        snap = rngstate.read(p2s.Ram.load(st))
        hits = rngstate.locate(snap, vals, "rp")
        k = hits[0] if hits else None
        want = bidx - m
        print("stage %s: poll at flip %d, port burst at flip %d after m=%d draws; retail burst at draw %d (snapshot next draw %s) -> load the state at draw %d (advance %s)" % (stage, flip, bf, m, bidx, k, want, (want - k) if k is not None else "?"))
        if k is not None and out:
            adv = rngstate.advance(snap, rp=want - k)
            for key in ("eff", "prev", "mt"):
                adv.pop(key, None)
            rngstate.write(adv, "%s_%s.rng" % (out, stage), "stage %s: retail rp state at draw %d" % (stage, want))
            res[stage] = want - k
    return 0


if __name__ == "__main__":
    sys.exit(main())
