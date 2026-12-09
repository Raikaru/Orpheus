#!/usr/bin/env python3
"""dayloop.py: retail walks and the matching Orpheus routes over a stretch of the calendar (the day loop), TTY and state compared at every checkpoint.

A stretch is a chain of SEGMENTS. A segment starts in a state with control and ends in the next one; its kind is decided by where the control is:

  L   the 1F Lounge (f007_002) in the Evening (time 6): the sign-in sheet, "Go back to your room", Late Night "Sleep earlier", the day in cut-ins, to the next control
  F   the protagonist's room (f007_001) on a day off: the bed ("would you like to go back to sleep?" Yes), to the next control
  S1..S5  Classroom 2-F (f006_003) after school (After School free time): the walk home in five scene hops: door B, the stairs, the lobby exit, the gate and the Town Map
          (Dorm), the dorm door; ends in the Lounge with control (Evening). The teleports are the ones of tools/p3/routes/lib/school_to_lounge.route, done on retail by poking the
          hero's model matrix (p4hook --poke: gFldUnitsPc[0].mdl -> Model.mat -> RwMatrix.pos, the address read from the state the stage starts in)

  python dayloop.py retail  --card TAR --state S.p2s --kind L|Lload|F|auto --days N --name NAME   walk the retail game: one savestate and one printf trace per segment
                            (the first segment of a load: Lload when the hero stands where he was saved (up/right: 4/21, 5/11), L when he stands at the arrival spawn (down/right: 4/7))
  python dayloop.py route   --name NAME [--out FILE]        the Orpheus route that does the same (log CPn / dump cn steps at every checkpoint)
  python dayloop.py compare --name NAME --port-out FILE [--dumps PREFIX]   TTY (ttycmp) and state (state_diff) at every checkpoint, first difference of each

All files of a stretch: <work>/loops/NAME/: segments.json (the chain: kind, input state, output state, walk file, pokes, summary), seg<k>-<kind>.walk, seg<k>.printf.txt (the
retail debug TTY), seg<k>.p2s. Inputs are blind: retail takes input at fixed frames, so every segment is calibrated once (pass 1: long, to find where the control returns, read from the TTY
going quiet; pass 2: the exact tape, saved at that frame) and then replays bit-identically. Units: retail frames are vsyncs, the port's flips are two of them (hold down 10 flips = down 20).
"""
import argparse, collections, json, os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_cfg, p2s, pfdecode, runhook

F = p2s.F
HERE = os.path.dirname(os.path.abspath(__file__))

# calendar / scene words the retail walk engine can wait for (waitstate16 reads absolute u16): derived from the headers, never typed here
def addr_day():  return F.sym("gGlobalWork") + F.locate("DatGlobal", "calendarWork.daysSinceApr5")[0]
def addr_time(): return F.sym("gGlobalWork") + F.locate("DatGlobal", "calendarWork.time")[0]


class Tape:
    """presses and pokes at absolute frames (retail vsyncs from the start of the segment) -> a p4hook walk file"""
    def __init__(self):
        self.presses = []   # (frame, button, hold)
        self.spams = []     # (start frame, button, hold, every, count): p4hook's `btn@frame:hold/every*count` (at most 64 entries in all)
        self.pokes = []     # (frame, address, 32-bit value)
        self.end = 0

    def press(self, frame, btn, hold=6):
        self.presses.append((frame, btn, hold))

    def spam(self, btn, start, every, until, hold=6):
        if until > start:
            self.spams.append((start, btn, hold, every, (until - start + every - 1) // every))

    def poke_pos(self, frame, base, x, y, z):
        for i, v in enumerate((x, y, z)):
            self.pokes.append((frame, base + 4 * i, p2s.f32bits(v)))

    def script_arg(self):
        """the presses as p4hook's --script spec `btn@frame:hold,...` (frames from the start of the state; the script clock was measured against the same frames the walk engine's
        `wait:` counts, and its presses are exact: the walk engine's own `press:` came out about 10 frames longer on the hero's d-pad walks)"""
        parts = ["%s@%d:%d" % (b, f, h) for f, b, h in sorted(self.presses)]
        parts += ["%s@%d:%d/%d*%d" % (b, f, h, e, n) for f, b, h, e, n in sorted(self.spams)]
        return ",".join(parts)

    def walk_text(self, header=()):
        """the walk file only waits and saves: `--walk-save` writes the state when it ends (the presses come from --script)"""
        lines = ["# " + h for h in header]
        lines.append("timeout:%d" % (self.end + 600))
        lines.append("wait:%d" % max(1, self.end - 1))
        lines.append("exit")
        return "\n".join(lines) + "\n"

    def hook_args(self):
        out = []
        for f, a, v in sorted(self.pokes):
            out += ["--poke", "0x%08x=0x%08x@%d" % (a, v, f)]
        return out


# ---- what a segment is (retail side): the tape builders. All frames relative to the state the segment starts in.
def vpad_update_address():
    """K_VPad_UpdateTask, the update function of the task `player pad proc` (src/Kosaka/k_vpad.c), from the decomp's symbol table: it runs once per game frame while that task exists, i.e. while
    the hero can be given control. Fallback: the address of gate 543."""
    try:
        text = open(os.path.join(oracle_cfg.get("decomp"), "config", "symbol_addrs.txt"), errors="replace").read()
        m = re.search(r"^K_VPad_UpdateTask\s*=\s*0x([0-9A-Fa-f]+)", text, re.M)
        if m:
            return int(m.group(1), 16)
    except (OSError, SystemExit):
        pass
    return 0x001E05B0


VPAD_UPDATE = vpad_update_address()
SPAM_EVERY = 90          # a Cross every 90 vsync: the dialogue skipper (lib: `talk`), never faster than a page needs

def build_L(loaded, until):
    """sign-in sheet to the next day's first control. `loaded`: the state is a LOAD GAME state (the camera is the load camera: up/right) instead of an arrival (down/right)"""
    t = Tape()
    if loaded:
        t.press(30, "up", 20)
        t.press(70, "right", 12)
    else:
        t.press(30, "down", 20)       # = Orpheus `hold down 10` (flips)
        t.press(80, "right", 6)       # = `hold right 3`
    t.press(130, "cross", 6)          # the sheet: "What will you do?" ...
    t.press(230, "cross", 6)
    t.press(310, "down", 6)           # Save / Go back to your room / Do nothing: Go back
    t.press(370, "cross", 6)
    t.spam("cross", 510, SPAM_EVERY, until)    # "Will you go back to your room now?" Yes, Late Night "Sleep earlier", the day's cut-ins
    t.end = until
    return t


# the teleports of tools/p3/routes/lib/school_to_lounge.route, stage by stage. `pos` is where the hero is put (retail: a poke of the model matrix), `dst` the scene the stage ends in,
# `cands` the d-pad nudges tried in that order (direction, vsyncs held) after the teleport until the stage reaches `dst`: the doors want the hero to face their area point, and which d-pad key
# does that depends on the camera, so it is probed once per stage and written into the segment's walk file. `after` are walks that follow the nudge (S5: from the dorm's entrance to its door).
NUDGES = [("left", 4), ("up", 4), ("down", 4), ("right", 4), (None, 0), ("left", 12), ("up", 12), ("down", 12), ("right", 12)]
STAGES = {
    "S1": dict(src=(6, 3), dst=(6, 4), pos=(597, 3, 581)),
    "S2": dict(src=(6, 4), dst=(6, 1), pos=(-3000, -56, -495)),
    "S3": dict(src=(6, 1), dst=(6, 2), pos=(12, 3, 1510)),
    "S4": dict(src=(6, 2), dst=(7, 9), pos=(-6, 3, 2540), townmap=True),
    "S5": dict(src=(7, 9), dst=(7, 2), pos=None, after=[("left", 22), ("up", 84)]),
    "F":  dict(src=(7, 1), dst=None, pos=(-85, 3, -101), hit="bed_in"),     # a day off: the bed (hit box 3401, script bed_in): "go back to sleep?" Yes
}


def build_stage(kind, base, until, nudge=None, cross_until=None):
    """one scene hop of the walk home; base = address of the hero's position floats in the starting state; nudge = (direction, vsyncs) from the probe;
    cross_until: the frame the Cross spam of the gate stops at (S4: the Town Map opens after it)"""
    s = STAGES[kind]
    t = Tape()
    f = 20
    if s["pos"] is not None:
        t.poke_pos(f, base, *s["pos"])
        if nudge and nudge[0]:
            t.press(f + 10, nudge[0], nudge[1])
            f += 10 + nudge[1]
    for d, n in s.get("after", []):
        t.press(f, d, n)
        f += n + 8
    t.spam("cross", f + 20, 30 if s.get("townmap") else SPAM_EVERY, cross_until or until, hold=6)
    t.end = until
    return t


# ---- reading the state a segment ended in
SUCC = {"S1": "S2", "S2": "S3", "S3": "S4", "S4": "S5"}   # the walk home: S5 ends in the lounge (classify)


def classify(summary):
    sc, tm = summary["scene"], summary["time"]
    if sc == (7, 2) and tm == 6:
        return "L"
    if sc == (7, 1):
        return "F"      # a day off: control in the protagonist's room (time 4)
    if sc == (6, 3) and tm == 5:
        return "S1"
    return None


def control_candidates(vpad_trace, tested, limit, after=650, gap=40, settle=90, later=(210, 510, 1110, 2310, 4710)):
    """frames at which the hero may have the control, from p4hook's --call-trace of K_VPad_UpdateTask (the update of the task `player pad proc`: one call per game frame while a scene
    has the hero up; the task is made when the scene's arrival script ends, so a run of calls that starts after a scene load is the earliest moment of control, but a dialogue inside the
    scene may still hold the control back): every run of calls that starts after the sheet gives start + settle, then start + settle + `later` while the run lasts. Not tested yet, in
    frame order, the first `limit`. A run ends where the calls stop for more than `gap` frames"""
    frames = []
    if os.path.exists(vpad_trace):
        for ln in open(vpad_trace):
            m = re.match(r"f(\d+) #\d+ ", ln)
            if m:
                frames.append(int(m.group(1)))
    runs, prev = [], None
    for f in sorted(set(frames)):
        if prev is None or f - prev > gap:
            runs.append([f, f])
        else:
            runs[-1][1] = f
        prev = f
    out = []
    for start, end in runs:
        if start <= after:
            continue
        for d in (0,) + tuple(later):
            f = start + settle + d
            if f <= end and f not in tested:
                out.append(f)
    return sorted(out)[:limit]


def tty_quiet_frame(lines, after=0):
    """where control returns, from a pass-1 trace: the frame of the last `end <fNNN_NNN_init>` (the arrival script of the scene that is loaded last: the hero is free when it ends), else the
    last scene / script / message line"""
    ev = re.compile(r"(procedure start <|start <|end <|push kai page|itfMesMngRequestMessage|free script memory|Scene data load|!!!!!!!|## NO EVENT|open message request)")
    last_ev, last_end, last_load = after, None, -1
    for ln in lines:
        m = re.match(r"f\s*(\d+) ra=[0-9a-f]+ (.*)$", ln)
        if not m:
            continue
        f, txt = int(m.group(1)), m.group(2)
        if ev.search(txt):
            last_ev = max(last_ev, f)
        if "Scene data load" in txt:
            last_load = f
            last_end = None
        if re.search(r"end <f\d{3}_\d{3}_init>", txt):
            last_end = f
    return (last_end + 30) if last_end is not None and last_end >= last_load else last_ev


class Stretch:
    def __init__(self, name, card):
        self.name, self.card = name, card
        self.dir = oracle_cfg.work("loops", name)
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, "segments.json")
        self.segs = json.load(open(self.path))["segments"] if os.path.exists(self.path) else []

    def save(self):
        with open(self.path, "w") as f:
            json.dump({"card": self.card, "segments": self.segs}, f, indent=1)

    def fp(self, k, ext):
        return os.path.join(self.dir, "seg%02d%s" % (k, ext))

    def run(self, k, state_in, tape, tag, save_to, trace=True, save_at=()):
        walk = self.fp(k, "-%s.walk" % tag)
        out = self.fp(k, "-%s.run" % tag)
        with open(walk, "w", newline="\n") as f:
            f.write(tape.walk_text(["seg%d %s from %s: %d presses (in the command line: --script, kept in %s.cmd), %d pokes" % (k, tag, os.path.basename(state_in), len(tape.presses) + sum(x[4] for x in tape.spams), os.path.basename(out), len(tape.pokes))]))
        for ext in ("", ".stderr.txt", ".cmd"):
            if os.path.exists(out + ext):
                os.remove(out + ext) if os.path.isfile(out + ext) else None
        for d in (out, out + ".card", out + ".data"):
            if os.path.isdir(d):
                import shutil
                shutil.rmtree(d)
        if os.path.exists(save_to):
            os.remove(save_to)
        trace_path = self.fp(k, "-%s.printf.jsonl" % tag)
        if os.path.exists(trace_path):
            os.remove(trace_path)       # p4hook never overwrites evidence
        args = ["--software-gs", "--no-golden", "--state", state_in, "--walk", walk, "--walk-save", save_to] + tape.hook_args()
        if tape.presses or tape.spams:
            args += ["--script", tape.script_arg(), "--script-hold", "3"]
        trace_path = self.fp(k, "-%s.printf.jsonl" % tag)
        for fr, path in save_at:
            if os.path.exists(path):
                os.remove(path)
            args += ["--save-at", "%d:%s" % (fr, path)]
        if trace:
            args += ["--call-trace", "005225a8:" + trace_path, "--call-mem", "a1:48"]
            vp = self.fp(k, "-%s.vpad.jsonl" % tag)
            if os.path.exists(vp):
                os.remove(vp)
            args += ["--call-trace", "%08x:%s" % (VPAD_UPDATE, vp)]
        rc, wall = runhook.run(out, args, card=self.card, timeout=900)
        return rc, wall, walk, trace_path

    def quick(self, k, tag, state_in, tape, trace=False):
        """a short run for calibration: the end state's summary (and the TTY lines when trace)"""
        out_state = self.fp(k, "-%s.p2s" % tag)
        rc, wall, walk, trace_path = self.run(k, state_in, tape, tag, out_state, trace=trace)
        r = p2s.Ram.load(out_state)
        lines = pfdecode.decode(trace_path, p2s.Ram.load(state_in)) if trace else []
        return p2s.summary(r), lines, r

    def has_control(self, k, state):
        """the hero takes the d-pad: a short run from the state with `down` held; True when his position changed (the field's own control flag is a pointer chain the walk engine cannot read)"""
        before = p2s.heropos(p2s.Ram.load(state))
        t = Tape()
        t.press(10, "down", 24)
        t.end = 60
        out = self.fp(k, "-ctl.p2s")
        self.run(k, state, t, "ctl", out, trace=False)
        after = p2s.heropos(p2s.Ram.load(out))
        return before is not None and after is not None and max(abs(a - b) for a, b in zip(before[:3], after[:3])) > 1.0

    def probe_nudge(self, k, kind, state_in, base):
        """the d-pad nudge after the teleport that makes the stage's door script run: the first candidate whose short run reaches the stage's scene (S4: the gate script)"""
        s = STAGES[kind]
        for cand in NUDGES:
            t = build_stage(kind, base, 900, nudge=cand)
            summ, lines, _ = self.quick(k, "probe", state_in, t, trace=True)
            if s.get("hit"):
                hit = any(("<%s>" % s["hit"]) in ln for ln in lines)
            elif s.get("townmap"):
                hit = any("get_out_here" in ln for ln in lines)
            else:
                hit = summ["scene"] == s["dst"]
            print("    nudge %s: %s -> %s" % (cand, summ["scene"], "ok" if hit else "no"), flush=True)
            if hit:
                return cand
        raise SystemExit("no nudge worked for %s" % kind)

    def townmap(self, k, state_in, base, nudge):
        """S4: the gate script opens the Town Map. Returns (frame the Cross spam stops at, frame of the Up, frame of the Cross): the map takes input a fixed time after the script starts"""
        t = build_stage("S4", base, 900, nudge=nudge)
        summ, lines, _ = self.quick(k, "tm0", state_in, t, trace=True)
        tg = min(int(re.match(r"f\s*(\d+)", ln).group(1)) for ln in lines if "get_out_here" in ln)
        stop = tg + 2
        for w in range(60, 600, 30):                     # when does `y_LMapMenu proc` reach state 5 (takes input)?
            t = build_stage("S4", base, tg + w, nudge=nudge, cross_until=stop)
            summ, _, r = self.quick(k, "tm1", state_in, t)
            if self.map_state(r) == 5:
                print("    Town Map takes input %d frames after the gate script (frame %d)" % (w, tg), flush=True)
                return stop, tg + w + 30, tg + w + 90
        raise SystemExit("the Town Map never took input")

    @staticmethod
    def map_state(r):
        """the work of the task `y_LMapMenu proc`: +0 state (5 takes input), +0x96 the selected entry (y_lmap.c YLmapMenuWork, INPUT-SCRIPTS.md)"""
        name_off = F.field("KwlnTask", "name")["off"]
        for head in ("sRunningTaskHead", "sStagedTaskHead"):
            t = r.u32(F.sym(head))
            n = 0
            while t and n < 4096:
                if r.cstr(t + name_off, 24) == "y_LMapMenu proc":
                    return r.u32(r.u32(t + F.field("KwlnTask", "workData")["off"])) & 0xff
                t = r.u32(t + F.field("KwlnTask", "next")["off"])
                n += 1
        return None

    def segment(self, k, kind, state_in, frames_max=14000, until_proc_end=None):
        """calibrate (pass 1) and record (pass 2) one segment; returns its record. until_proc_end: the segment ends 30 frames after the first TTY line `end <NAME>` (a story stretch that does not give control back
        for a long time, e.g. 4/8: the school day, the station, the event of the evening) instead of at the first control; the Orpheus route waits for `proc_end=NAME`"""
        ram_in = p2s.Ram.load(state_in)
        hp = p2s.heropos(ram_in)
        base = hp[3] if hp else None
        extra = {}
        press_extra = []
        until = 14000 if kind in ("L", "Lload") else frames_max
        if kind in STAGES:
            until = 14000 if kind == "F" else 3000
            extra["nudge"] = self.probe_nudge(k, kind, state_in, base) if STAGES[kind]["pos"] is not None else None
            if STAGES[kind].get("townmap"):
                stop, f_up, f_cross = self.townmap(k, state_in, base, extra["nudge"])
                extra.update(cross_until=stop, up=f_up, cross=f_cross)
        def tape(until):
            if kind in ("L", "Lload"):
                return build_L(kind == "Lload", until)
            t = build_stage(kind, base, until, nudge=extra.get("nudge"), cross_until=extra.get("cross_until"))
            if "up" in extra:
                t.press(extra["up"], "up", 3)             # Town Map: Up from the first entry wraps to the Dorm
                t.press(extra["cross"], "cross", 6)
                t.spam("cross", extra["cross"] + 200, SPAM_EVERY, until)     # the arrival events
            return t
        # pass 1 records the debug TTY and the calls of the update of the task `player pad proc` (K_VPad_UpdateTask: the hero can have control only while it runs) of a long tape (the day
        # with the Cross spam); every run of those calls after the sheet is a candidate. Pass 2 replays the tape and cuts a savestate at up to 15 candidates in the same run; the first state in which the hero
        # walks (a short run with `down` held) is the segment's end: the FIRST control after the tape's start, which is where a state-keyed route (`talk until control`) stops too.
        out_state = self.fp(k, ".p2s")
        tested, end_frame, MAXC = set(), None, 15
        while end_frame is None:
            rc, wall, walk, trace = self.run(k, state_in, tape(until), "p1", self.fp(k, "-p1.p2s"))
            print("  seg%d %s pass 1 (%d frames): rc %s wall %.0fs" % (k, kind, until, rc, wall), flush=True)
            lines = pfdecode.decode(trace, ram_in)
            with open(self.fp(k, "-p1.printf.txt"), "w", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
            p1 = p2s.summary(p2s.Ram.load(self.fp(k, "-p1.p2s")))
            if until_proc_end:
                hit = [int(re.match(r"f\s*(\d+)", ln).group(1)) for ln in lines if ln.endswith(repr("end <%s>" % until_proc_end))]
                cand_frames = [hit[0] + 30] if hit else []
            else:
                cand_frames = control_candidates(self.fp(k, "-p1.vpad.jsonl"), tested, MAXC, after=650 if kind in ("L", "Lload", "F") else 40)   # the sheet scene's own run ends before 650
            if not cand_frames:
                if until >= 60000:
                    raise SystemExit("seg%d: no scene arrival script ended in %d frames" % (k, until))
                until *= 2
                continue
            print("  seg%d pass 1 ended: %s; %d candidate control points (the player pad task running) from frame %d to %d" % (k, p1, len(cand_frames), cand_frames[0], cand_frames[-1]), flush=True)
            t2 = tape(max(until, cand_frames[-1] + 60))
            cands = [(f, self.fp(k, "-c%d.p2s" % j)) for j, f in enumerate(cand_frames)]
            rc, wall, walk, trace = self.run(k, state_in, t2, "p2", out_state, save_at=cands)
            for fr, path in cands:
                tested.add(fr)
                if not os.path.exists(path):
                    continue
                ctl = True if until_proc_end else self.has_control(k, path)
                print("  seg%d pass 2: state at frame %d: control %s" % (k, fr, "yes" if ctl else "no") + (" (not tested: the segment ends at `end <%s>`)" % until_proc_end if until_proc_end else ""), flush=True)
                if ctl:
                    import shutil
                    shutil.copyfile(path, out_state)
                    end_frame = fr
                    break
            if end_frame is None:
                if until >= 60000:
                    raise SystemExit("seg%d: the control never came back in %d frames" % (k, until))
                until *= 2
        fc = end_frame
        print("  seg%d pass 2: rc %s wall %.0fs, ended at frame %d" % (k, rc, wall, fc), flush=True)
        lines = [ln for ln in pfdecode.decode(trace, ram_in) if int(re.match(r"f\s*(\d+)", ln).group(1)) <= fc]
        with open(self.fp(k, ".printf.txt"), "w", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        s2 = p2s.summary(p2s.Ram.load(out_state))
        nxt = SUCC.get(kind) or classify(s2)
        if kind in STAGES and STAGES[kind]["dst"] is not None and tuple(s2["scene"] or ()) != STAGES[kind]["dst"]:
            print("  WARNING: seg%d %s ended in scene %s, expected f%03d_%03d" % (k, kind, s2["scene"], *STAGES[kind]["dst"]))
            nxt = None
        rec = {"k": k, "kind": kind, "state_in": os.path.basename(state_in), "state_out": os.path.basename(out_state), "walk": os.path.basename(walk),
               "pokes": [["0x%08x" % a, "0x%08x" % v, f] for f, a, v in sorted(t2.pokes)], "frames": fc, "end": s2, "next": nxt, "pass1_end": p1, "extra": extra}
        if until_proc_end:
            rec["until_proc_end"] = until_proc_end
            rec["next"] = None
        return rec


# ---- the Orpheus side: one route for the whole chain, a `log SEG<k>` marker and a RAM `dump` at the end of every segment
ROUTE_STEPS = {
    "L":     ["hold down 10", "hold right 3", "spam cross every=40 until choice_ready timeout=1500", "press down", "wait choice_cursor=1", "press cross",
              "talk idle=60 until control timeout=12000"],
    "Lload": ["hold up 10", "hold right 6", "spam cross every=40 until choice_ready timeout=1500", "press down", "wait choice_cursor=1", "press cross", "talk idle=60 until control timeout=12000"],
    "F":     ["wait field=f007_001 control timeout=600", "teleport -85 3 -101 nudge=down post=0", "wait prompt timeout=60 stable=1", "press cross", "talk idle=60 until control timeout=12000"],
    "S1":    ["wait field=f006_003 control timeout=600", "teleport 597 3 581 nudge=up post=2", "hold down 8", "spam cross every=40 until field=f006_004 control timeout=3000"],
    "S2":    ["teleport -3000 -56 -495 nudge=up post=2", "wait field=f006_001 control timeout=3000"],
    "S3":    ["teleport 12 3 1510 nudge=left post=3", "spam cross every=40 until field=f006_002 timeout=3000", "talk idle=60 until control timeout=6000"],
    "S4":    ["teleport -6 3 2540 nudge=up post=2", "spam cross every=40 until menu=townmap timeout=1500", "sleep 20", "spam up every=10 hold=1 until slot=5 timeout=300", "press cross",
              "wait field=f007_009 control timeout=3000"],
    "S5":    ["hold left 11", "hold up 42", "talk idle=60 until field=f007_002 or field=f006_003 flag=3680 timeout=6000", "talk idle=60 until control timeout=14000"],
}
SETTLE = 30     # flips of standing still before a checkpoint dump: retail's checkpoint is the TTY going quiet + 60 vsync (+ more until the hero walks)


def make_route(st, load_fixture):
    lines = ["# dayloop.py: the Orpheus side of the retail stretch '%s' (generated: dayloop.py route). A `log SEG<k>` marker starts each segment, a `dump c<k>` ends it." % st.name,
             "# One segment per line of %s: the kinds are in tools/p3/oracle/dayloop.py (L the sign-in sheet to the next control, F a day off, S1..S5 the walk home from Classroom 2-F)." % os.path.basename(st.path)]
    if load_fixture:
        lines.append("include ../../routes/lib/load_slot1.route")
    for sg in st.segs:
        k, kind = sg["k"], sg["kind"]
        lines.append("log SEG%d %s begin" % (k, kind))
        if k == 1 and load_fixture:
            lines.append("wait field=f007_002 control timeout=3000")      # the fixture is loaded (lib/load_slot1.route): the lounge with control
        steps = list(ROUTE_STEPS[kind])
        if sg.get("until_proc_end"):
            steps[-1] = "talk idle=60 until proc_end=%s timeout=14000" % sg["until_proc_end"]        # the retail segment ends at this TTY line, not at a control
        lines += steps
        lines += ["sleep %d" % SETTLE, "dump c%d" % k, "log SEG%d end" % k]
    lines += ["sleep 20", "exit 0"]
    return "\n".join(lines) + "\n"


def split_port(path):
    """the port's stdout split at the `SEG<k> ... begin` markers: {k: [lines]}; also the `dump cK` file flips"""
    chunks, cur, dumps = {}, None, {}
    for ln in open(path, errors="replace"):
        ln = ln.rstrip("\r\n")
        m = re.search(r"\[input_script\] log: flip=(\d+) SEG(\d+) \w+ begin", ln)
        if m:
            cur = int(m.group(2))
            chunks[cur] = []
            continue
        m = re.search(r"\[input_script\] dump c(\d+): flip=(\d+) -> (\S+)_(\d+)\.bin", ln)
        if m:
            dumps[int(m.group(1))] = int(m.group(4))
        if cur is not None:
            chunks[cur].append(ln)
    return chunks, dumps


def _where(items, i, j, tag):
    """the frame/flip stamps near position i of one side (the nearest line with a stamp at or before it)"""
    k = min(i, len(items) - 1)
    while k >= 0 and items[k][1] is None:
        k -= 1
    return items[k][1] if k >= 0 else None


def compare(st, port_out, dump_prefix, timing=True, max_blocks=10):
    """per segment: the retail TTY against the port's lines of the same segment (structural lines, then every line), the timing report, and the game state at the checkpoint.
    Every differing block is reported with the retail frame and the port flip of its first point."""
    import tempfile, difflib, ttycmp, state_diff
    chunks, dumps = split_port(port_out)
    report, summary = [], []
    classes = {}        # (kind, text) -> [count, first segment, retail frame, port flip]
    def note(kind, text, k, rf, pf):
        c = classes.setdefault((kind, text), [0, k, rf, pf])
        c[0] += 1
    for sg in st.segs:
        k = sg["k"]
        retail = st.fp(k, ".printf.txt")
        if k not in chunks:
            report.append("SEG%d %s: not in the port output" % (k, sg["kind"]))
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".out", delete=False, newline="\n") as f:
            f.write("\n".join(chunks[k]) + "\n")
            tmp = f.name
        R = ttycmp.split_glued([x for x in ttycmp.retail_lines(retail) if x[0]])
        P = ttycmp.split_glued([x for x in ttycmp.port_lines(tmp) if x[0]])
        os.unlink(tmp)
        Rs, Ps = ttycmp.structural(R), ttycmp.structural(P)
        res = {}
        for label, a_, b_ in (("structural", Rs, Ps), ("all", R, P)):
            sm = difflib.SequenceMatcher(None, [it[0] for it in a_], [it[0] for it in b_], autojunk=False)
            res[label] = (a_, b_, sm, [o for o in sm.get_opcodes() if o[0] != "equal"])
        sa, sb, ssm, sops = res["structural"]
        aa, ab, asm, aops = res["all"]
        report.append("SEG%d %s (%s -> day %d time %d f%03d_%03d, retail %d frames): structural lines retail %d / port %d, similarity %.4f, %d differing blocks; all lines %d / %d, %.4f, %d blocks" % (
            k, sg["kind"], sg["state_in"], sg["end"]["days"], sg["end"]["time"], *sg["end"]["scene"], sg["frames"], len(sa), len(sb), ssm.ratio(), len(sops), len(aa), len(ab), asm.ratio(), len(aops)))
        summary.append((k, sg["kind"], len(sops), len(aops)))
        # classes of difference over all segments: a line only one side prints, or the same line at another place (order jitter)
        a_, b_, sm, ops = res["all"]
        dele, ins = [], []
        for tag, i1, i2, j1, j2 in ops:
            dele += [(it[0], it[1], it[2]) for it in a_[i1:i2]]
            ins += [(it[0], it[1], it[2]) for it in b_[j1:j2]]
        insn = collections.Counter(x for x, _, _ in ins)
        for x, f, raw in dele:
            if insn.get(x):
                insn[x] -= 1
                note("order jitter (the line is printed at another place)", x, k, f, None)
            else:
                note("retail only", x, k, f, None)
        deln = collections.Counter(x for x, _, _ in dele)
        for x, f, raw in ins:
            if deln.get(x):
                deln[x] -= 1
            else:
                note("port only", x, k, None, f)
        for label in ("structural", "all"):
            a_, b_, sm, ops = res[label]
            for n, (tag, i1, i2, j1, j2) in enumerate(ops[:max_blocks]):
                rf, pf = _where(a_, i1, j1, tag), _where(b_, j1, i1, tag)
                report.append("    %s block %d: %s at retail line %d (f%s) / port line %d (flip %s)" % (label, n + 1, tag, i1, rf, j1, pf))
                for it in a_[i1:i2][:3]:
                    report.append("        - retail f%s: %s" % (it[1], it[2][:100]))
                for it in b_[j1:j2][:3]:
                    report.append("        + port  [f%s]: %s" % (it[1], it[2][:100]))
                if i2 - i1 > 3 or j2 - j1 > 3:
                    report.append("        ... %d retail / %d port lines in the block" % (i2 - i1, j2 - j1))
            if len(ops) > max_blocks:
                report.append("    %s: %d more blocks" % (label, len(ops) - max_blocks))
        eqa = [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in asm.get_opcodes() if tag == "equal"]
        vd = ttycmp.value_diffs(aa, ab, eqa)
        report.append("    value differences (aligned lines that print other numbers than retail: event ids, times, counts; addresses and floats masked): %d" % len(vd))
        for rs, ps, ra, pa in vd[:max_blocks]:
            report.append("        retail f%s %r  port [f%s] %r" % (rs, ra[:80], ps, pa[:80]))
        summary[-1] = summary[-1] + (len(vd),)
        if timing:
            eq = [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in ssm.get_opcodes() if tag == "equal"]
            tl, ti = ttycmp.timing(sa, sb, eq, 30, 8)
            report += ["    " + x.strip() for x in tl]
        # the state at the checkpoint
        if k in dumps and dump_prefix:
            d = "%s_%d.bin" % (dump_prefix, dumps[k])
            if os.path.exists(d):
                lines, results, _ = state_diff.compare(p2s.Ram.load(st.fp(k, ".p2s")), p2s.Ram.load(d), "retail", "port")
                nd = sum(1 for v in results.values() if v == "DIFF")
                ne = sum(1 for v in results.values() if v == "EXPECTED")
                report.append("    state at the checkpoint: %d regions match, %d differ only in expected ways (RNG, standing time), %d differ" % (len(results) - nd - ne, ne, nd))
                for x in lines:
                    if x.startswith(("[DIFF]", "[EXPECTED]")) or (x.startswith("  ") and not x.startswith("  retail:") and not x.startswith("  port:")):
                        report.append("        " + x)
            else:
                report.append("    state at the checkpoint: dump %s not found" % d)
    report.append("")
    report.append("CLASSES OF TTY DIFFERENCE over all segments (aligned by difflib, text normalised; count, first segment, retail frame / port flip of the first):")
    for (kind, text), (n, k, rf, pf) in sorted(classes.items(), key=lambda kv: (kv[0][0], -kv[1][0])):
        report.append("  %-56s x%-3d SEG%-2d retail f%-6s port flip %-6s  %s" % (kind, n, k, rf if rf is not None else "-", pf if pf is not None else "-", text[:90]))
    return report, summary


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("retail")
    r.add_argument("--name", required=True)
    r.add_argument("--card", required=True)
    r.add_argument("--state", required=True)
    r.add_argument("--kind", default="auto")
    r.add_argument("--days", type=int, default=1, help="stop after this many L/F segments")
    r.add_argument("--max-segments", type=int, default=12)
    r.add_argument("--until-proc-end", default=None, help="end the first segment at the debug-TTY line `end <NAME>` instead of at the first control (a story stretch that keeps the control away: 4/8 up to the station, `f009_001_init`)")
    o = sub.add_parser("route")
    o.add_argument("--name", required=True)
    o.add_argument("--card", default=None)
    o.add_argument("--no-load", action="store_true", help="the first segment starts in a state with control (no load_slot1.route)")
    o.add_argument("--out", default=None)
    c = sub.add_parser("compare")
    c.add_argument("--name", required=True)
    c.add_argument("--port-out", required=True)
    c.add_argument("--dumps", default=None, help="prefix of the port's RAM dumps (<prefix>_<flip>.bin)")
    c.add_argument("--card", default=None)
    a = ap.parse_args()
    if a.cmd == "route":
        st = Stretch(a.name, a.card)
        text = make_route(st, not a.no_load)
        out = a.out or os.path.join(HERE, "routes", "loop-%s.route" % a.name)
        with open(out, "w", newline="\n") as f:
            f.write(text)
        print(out, len(st.segs), "segments")
        return
    if a.cmd == "compare":
        st = Stretch(a.name, a.card)
        rep, summ = compare(st, a.port_out, a.dumps)
        text = ("\n".join(rep) + "\n").encode("ascii", "backslashreplace").decode("ascii")      # retail's undecoded %s arguments are binary
        print(text)
        with open(os.path.join(st.dir, "compare.txt"), "w", newline="\n") as f:
            f.write(text)
        return
    if a.cmd == "retail":
        st = Stretch(a.name, a.card)
        state, kind = a.state, a.kind
        nday = 0
        k = len(st.segs) + 1
        if st.segs:
            state = os.path.join(st.dir, st.segs[-1]["state_out"])
            kind = st.segs[-1]["next"]
        while k <= a.max_segments and nday < a.days:
            if kind == "auto":
                kind = classify(p2s.summary(p2s.Ram.load(state)))
            if kind is None:
                print("stop: the state is not a known control state:", p2s.summary(p2s.Ram.load(state)))
                break
            print("seg%d %s from %s" % (k, kind, os.path.basename(state)), flush=True)
            rec = st.segment(k, kind, state, until_proc_end=a.until_proc_end if k == len(st.segs) + 1 and a.until_proc_end else None)
            st.segs.append(rec)
            st.save()
            print("  -> %s; next %s" % (rec["end"], rec["next"]), flush=True)
            state = os.path.join(st.dir, rec["state_out"])
            kind = rec["next"]
            if rec["kind"] in ("L", "Lload", "F"):
                nday += 1
            k += 1


if __name__ == "__main__":
    main()
