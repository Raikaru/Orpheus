#!/usr/bin/env python3
"""btlretail.py: the retail side of an RNG-aligned battle comparison (docs/p3/ORACLE.md "RNG-aligned battle comparison"): from a memory-card fixture to a fight of the retail game, with a command tape, the
call traces of the generators and the checkpoint savestates. Retail under p4hook is deterministic, so every run from the same state with the same pokes and presses replays bit-identically.

    btlretail.py entrance --card TAR --out NAME                 boot + LOAD GAME from the fixture (tartarus-entrance-4-22: the Entrance, f032_002, control) -> states/NAME.p2s
    btlretail.py gate STATE --card TAR --out NAME               the Clock gate: the hero's model position is poked onto the gate (3401 at (-3, 628, -663)), `up` and Cross spam: "Are you ready?" Yes, the
                                                                    2F floor f021_000 is built (`init_village` f813: the floor burst at f833; `dng_floor_init` f1001: the enemies at f1007) and has control;
                                                                    states/NAME_{A,B,floor}.p2s (before the floor build / before the enemy placement / floor idle) and the RpRandom trace
    btlretail.py enemies STATE                                  the field enemies of the floor (gFldUnitsEc): index, position
    btlretail.py fight STATE K --card TAR --out NAME [--pattern cross:10,cross:40]   the party poked onto field enemy K (3 units x (x, z) = 6 pokes: p4hook takes at most 8), `up` held: contact; the tape is found by
                                                                    iteration (Cross for Attack, Cross for the first foe, 10 / 40 vsyncs after every `ATTACK : ON` of the TTY: the wheel opens) until no new wheel
                                                                    appears; then the reference run: printf + RpRandom + effMiscRand + datCalcRand call traces and savestates before the first battle roll, at every
                                                                    later wheel and after the last roll; NAME.json; the RNG snapshot before the first roll (rngstate.py roll) -> NAME.rng

Everything lands under <work>/ (states/, out/, snaps/): private (savestates are game data). One retail run at a time on the local machine (the maintainer's PC): the runs are headless and below normal priority.
"""
import json, os, re, shutil, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracle_cfg, p2s, runhook, rngstate

WORK = oracle_cfg.get("work")
BOOT = "start@1850:6,start@2500:6,cross@3100:6,cross@3700:6,cross@4100:6,cross@4500:6,cross@4900:6"
GATE = (-3.0, 628.0, -663.0)             # hit box 3401 of f032_002: the Clock gate (scenelist.py)
A_ENEMIES, A_ENEMY_COUNT = 0x0086eda0, 0x007ce28c    # gFldUnitsEc, its count (input_script.c)
FLDUNIT = 0x1c0
PRINTF = "005225a8"
RPRANDOM, EFFRAND, DATCALCRAND = "00488f30", "00357fd0", "002ffbc0"


def path(*p):
    return os.path.join(WORK, *p)


def run(name, state, frames, card, script="", pokes=(), saves=(), traces=(), hold=3, extra=()):
    """one retail run: out/NAME*; returns the return code. traces: [(address, file)] besides the printf trace (name.printf.jsonl, decoded to out/NAME.txt against `state`)"""
    out = path("out", name)
    for sfx in ("", ".card", ".data"):
        if os.path.isdir(out + sfx):
            shutil.rmtree(out + sfx)
        elif os.path.exists(out + sfx):
            os.remove(out + sfx)
    for s in saves:
        p = path("states", "%s_%d.p2s" % (name, s))
        if os.path.exists(p):
            os.remove(p)                    # p4hook refuses to overwrite evidence
    for fn in [path("out", name + ".printf.jsonl")] + [f for _, f in traces]:
        if os.path.exists(fn):
            os.remove(fn)
    args = ["--software-gs", "--no-golden", "--frames", str(frames), "--script-hold", str(hold)]
    if state:
        args += ["--state", os.path.relpath(state, os.getcwd()) if os.path.isabs(state) else state]
    if script:
        args += ["--script", script]
    args += ["--call-trace", "%s:%s" % (PRINTF, path("out", name + ".printf.jsonl")), "--call-mem", "a1:48"]
    for addr, fn in traces:
        args += ["--call-trace", "%s:%s" % (addr, fn)]
    for s in saves:
        args += ["--save-at", "%d:%s" % (s, path("states", "%s_%d.p2s" % (name, s)))]
    for addr, val, frame in pokes:
        args += ["--poke", "0x%08x=0x%08x@%d" % (addr, val, frame)]
    rc, wall = runhook.run(out, args + list(extra), card=card, timeout=600)
    if state and os.path.exists(out + ".printf.jsonl"):
        subprocess.run([sys.executable, path_tool("pfdecode.py"), out + ".printf.jsonl", state, "--out", out + ".txt"], capture_output=True)
    return rc


def path_tool(n):
    return os.path.join(HERE, n)


def tty_events(name):
    """[(vsync, text)] of the decoded printf trace of run NAME"""
    ev = []
    for ln in open(path("out", name + ".txt"), errors="replace"):
        m = re.match(r"f\s*(\d+) ra=\w+ '(.*)'", ln)
        if m:
            ev.append((int(m.group(1)), m.group(2)))
    return ev


def hero_pos_addrs(state):
    """the addresses of the x, y, z floats of the party's field units (gFldUnitsPc[0..2]: Model.mat.pos)"""
    r = p2s.Ram.load(state)
    out = []
    for k in range(3):
        u = p2s.F.sym("gFldUnitsPc") + FLDUNIT * k
        mdl = r.u32(u + p2s.F.field("FldUnit", "mdl")["off"])
        if 0x100000 <= mdl < 0x2000000:
            out.append(mdl + p2s.F.field("Model", "mat")["off"] + p2s.F.field("RwMatrix", "pos")["off"])
    return out


def enemies(state):
    r = p2s.Ram.load(state)
    out = []
    for i in range(min(r.u32(A_ENEMY_COUNT), 40)):
        u = A_ENEMIES + FLDUNIT * i
        mdl = r.u32(u + 0x50)
        if 0x100000 <= mdl < 0x2000000:
            out.append((i, struct.unpack_from("<fff", r.d, mdl + 0x30)))
    return out


def parse_pattern(text):
    """`cross:10,cross:40` -> [("cross", 10), ("cross", 40)]: the presses of a turn, in vsyncs after the wheel's `ATTACK : ON`"""
    return [(t.split(":")[0], int(t.split(":")[1])) for t in text.split(",")]


def cmd_entrance(a):
    card, name = a[a.index("--card") + 1], a[a.index("--out") + 1]
    rc = run(name, None, 7000, card, script=BOOT, saves=[6400], hold=6)
    os.replace(path("states", "%s_6400.p2s" % name), path("states", name + ".p2s"))
    print("rc", rc, "->", path("states", name + ".p2s"))


def cmd_gate(a):
    state, card, name = a[0], a[a.index("--card") + 1], a[a.index("--out") + 1]
    base = hero_pos_addrs(state)[0]
    pokes = [(base + 4 * i, p2s.f32bits(v), 20) for i, v in enumerate(GATE)]
    rc = run(name, state, 2400, card, script="up@16:30,cross@30:6/40*40", pokes=pokes, saves=[806, 994, 2300],
             traces=[(RPRANDOM, path("out", name + ".rp.txt"))])
    for tag, f in (("A", 806), ("B", 994), ("floor", 2300)):
        os.replace(path("states", "%s_%d.p2s" % (name, f)), path("states", "%s_%s.p2s" % (name, tag)))
    print("rc", rc, "states", name + "_{A,B,floor}.p2s")


def cmd_enemies(a):
    r = p2s.Ram.load(a[0])
    print("hero", p2s.heropos(r))
    for i, p in enemies(a[0]):
        print(i, "(%.1f, %.1f, %.1f)" % p)


def wheels_of(name):
    return [f for f, t in tty_events(name) if t == "ATTACK : ON"]


def cmd_fight(a):
    state, k, card, name = a[0], int(a[1]), a[a.index("--card") + 1], a[a.index("--out") + 1]
    pattern = parse_pattern(a[a.index("--pattern") + 1]) if "--pattern" in a else [("cross", 10), ("cross", 40)]
    en = dict(enemies(state))
    x, _, z = en[k]
    bases = hero_pos_addrs(state)
    pokes = [(b + off, p2s.f32bits(v), 4) for b in bases for off, v in ((0, x), (8, z))]     # x and z only: at most 8 pokes
    presses, handled = [], 0
    for it in range(12):                                          # the tape: the pattern (default Cross = Attack, Cross = the first foe) after every wheel
        script = ",".join(["up@3:40"] + ["%s@%d:6" % bf for bf in presses])
        run("%s_t%d" % (name, it), state, 4500, card, script=script, pokes=pokes)
        w = wheels_of("%s_t%d" % (name, it))
        print("iteration", it, "wheels", w, "presses", presses)
        if len(w) <= handled:
            break
        for f in w[handled:]:
            presses += [(b, f + off) for b, off in pattern]
        handled = len(w)
    ev = tty_events("%s_t%d" % (name, it))
    dead = next((f for f, t in ev if t.startswith("num_unit_dead")), None)
    result = next((f for f, t in ev if t.startswith("player lv")), None)
    dcr_probe = path("out", name + "_probe.dcr.txt")
    run(name + "_probe", state, w[0] + 40, card, script=",".join(["up@3:40"]), pokes=pokes, traces=[(DATCALCRAND, dcr_probe)])
    v_first = rngstate.parse_trace(dcr_probe)[0][0]              # the first battle roll (the actions' set-up rolls) of this fight
    saves = [v_first - 8] + [f + 4 for f in w[1:]] + ([dead + 4] if dead else []) + ([result + 10] if result else [])
    script = ",".join(["up@3:40"] + ["%s@%d:6" % bf for bf in presses])
    run(name, state, (result or (dead + 200 if dead else 3000)) + 120, card, script=script, pokes=pokes, saves=saves,
        traces=[(RPRANDOM, path("out", name + ".rp.txt")), (EFFRAND, path("out", name + ".eff.txt")), (DATCALCRAND, path("out", name + ".dcr.txt"))])
    snap, info = rngstate.snapshot_before_first_roll(path("states", "%s_%d.p2s" % (name, saves[0])), path("out", name + ".rp.txt"), path("out", name + ".eff.txt"), path("out", name + ".dcr.txt"))
    os.makedirs(path("snaps"), exist_ok=True)
    rngstate.write(snap, path("snaps", name + ".rng"), info)
    meta = {"enemy": k, "state": state, "wheels": w, "presses": presses, "pattern": pattern, "first_roll": v_first, "dead": dead, "result": result, "saves": saves, "pos": (x, z), "snapshot": info}
    json.dump(meta, open(path("out", name + ".json"), "w"), indent=1)
    print(json.dumps(meta))


def main():
    a = sys.argv[1:]
    cmds = {"entrance": cmd_entrance, "gate": cmd_gate, "enemies": cmd_enemies, "fight": cmd_fight}
    if not a or a[0] not in cmds:
        print(__doc__)
        return 2
    os.makedirs(path("states"), exist_ok=True)
    os.chdir(WORK)
    cmds[a[0]](a[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
