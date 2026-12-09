#!/usr/bin/env python3
"""ub-cmp.py REFTAG TAG ROUTE...: compare two runs (state lines, step lines, audio hash). Prints one line per route and, on a difference, the first differing state lines."""
import re
import sys

import os
EV = os.environ.get("DIFFBUILD_EVIDENCE", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-evidence", "diffbuild")).rstrip("/") + "/"
STEP = re.compile(r"^\[input_script\] line \d+ ok flip=(\d+) waited=(\d+): (.*)$")


def norm(l):
    l = re.sub(r"mgr=[0-9a-f]+", "mgr=X", l)
    # the harness's battle-menu readout (menu= wheel= skill= item= pers=) reads the panel's work whether or not it is initialised: noise when the heap differs
    l = re.sub(r"menu=\S+ wheel=\S+ skill=\S+ item=\S+ pers=\S+", "menu=M", l)
    l = re.sub(r"turn=\S+ tgt=\S+ ready=", "turn=T ready=", l)
    if MASK_BATTLE:
        # game-state fields only: the harness's own readouts (hero=, prompt=, hit=, npc=, tgt=, fc=, f8=, open=, bcm=, battle's action set, msg ready flag, ...) are dropped
        keep = ("field=", "control=", "choice=", "town=", "tasks=", "fparty", "equipped=", "wcmd=", "nexp=", "floor=", "access=", "date=", "time=", "party")
        toks = l.split(" ")
        out = [toks[0]]
        for t in toks[1:]:
            if t.startswith("msg="):
                out.append(t.rstrip("R"))
            elif t.startswith("battle="):
                out.append("battle=" + t.split("/")[0].split("=")[1])
            elif t.startswith(keep) or re.match(r"^\d+:\S+/\S+/f", t) or re.match(r"^L1[0-9a-f]+$", t) or t.endswith("]"):
                out.append(t)
        l = " ".join(out)
    return l


MASK_BATTLE = False
FLIPS = {}


def load(tag, route):
    p = EV + "remote-ub-%s-%s" % (tag, route)
    try:
        lines = open(p + ".out", encoding="utf-8", errors="replace").read().split("\n")
    except OSError:
        return None
    state = []
    flips = []
    for l in lines:
        if l.startswith("[state flip="):
            n = norm(l)
            if MASK_BATTLE and state and state[-1].split(" ", 2)[2] == n.split(" ", 2)[2]:
                continue          # a line that only a masked readout changed
            state.append(n)
            flips.append(l.split(" ")[1])
    steps = [STEP.match(l).groups() for l in lines if STEP.match(l)]
    traps = [l.split(" called from")[0] for l in lines if l.startswith("p4pc: TRAP ")]
    end = next((l for l in lines if l.startswith("[input_script] exit") or l.startswith("p4pc: INPUT_SCRIPT FAIL")), "no end")
    try:
        audio = open(p + ".audio.sha256").read().split()[0]
    except OSError:
        audio = "-"
    FLIPS[(tag, route)] = flips
    return state, steps, traps, end, audio


def main():
    ref, tag = sys.argv[1], sys.argv[2]
    verbose = False
    global MASK_BATTLE
    for route in sys.argv[3:]:
        if route == "-v":
            verbose = True
            continue
        if route == "-mb":
            MASK_BATTLE = True
            continue
        a, b = load(ref, route), load(tag, route)
        if a is None or b is None:
            print("%-6s missing (%s %s)" % (route, a is None, b is None))
            continue
        sa, ta, tra, ea, aa = a
        sb, tb, trb, eb, ab = b
        first = next((i for i in range(min(len(sa), len(sb))) if sa[i] != sb[i]), None)
        nd = sum(1 for i in range(min(len(sa), len(sb))) if sa[i] != sb[i]) + abs(len(sa) - len(sb))
        worst = 0
        stepsame = len(ta) == len(tb) and all(x[2] == y[2] for x, y in zip(ta, tb))
        for x, y in zip(ta, tb):
            worst = max(worst, abs(int(x[0]) - int(y[0])))
        ok = first is None and len(sa) == len(sb) and aa == ab and stepsame and worst == 0 and ea == eb
        print("%-6s %s state %d/%d differing=%d first=%s steps %d/%d same=%s flipdiff=%d audio %s end %s | %s" % (
            route, "SAME" if ok else "DIFF", len(sa), len(sb), nd, first, len(ta), len(tb), stepsame, worst,
            "same" if aa == ab else "DIFFERENT %s %s" % (aa[:8], ab[:8]), "same" if ea == eb else "DIFFERENT",
            "traps %d/%d" % (len(tra), len(trb))))
        if first is not None and True:
            for i in range(first, min(first + 2, len(sa), len(sb))):
                ta_, tb_ = sa[i].split(" "), sb[i].split(" ")
                print("    line %d: ref %s new %s" % (i, FLIPS.get((ref, route), ["?"] * (i + 1))[i] if i < len(FLIPS.get((ref, route), [])) else "?", FLIPS.get((tag, route), ["?"] * (i + 1))[i] if i < len(FLIPS.get((tag, route), [])) else "?"))
                print("      diff: " + " | ".join("%s -> %s" % (x, y) for x, y in zip(ta_, tb_) if x != y)[:600])


main()
