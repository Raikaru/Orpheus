#!/usr/bin/env python3
"""ttycmp.py: compare the game's debug TTY (printf) sequence of retail with the port's.

  ttycmp.py RETAIL.printf.txt PORT.out [PORT2.out ...] [--from=TEXT] [--to=TEXT] [--after=TEXT] [--structural] [--timing] [--timing-min=N] [--values] [--max=N] [--name=NAME] [--json]

RETAIL.printf.txt is pfdecode.py's output (p4hook --call-trace 005225a8:FILE --call-mem a1:48, decoded against the savestate the run started from). PORT.out is the stdout of an Orpheus
run (lrun.sh / rrun.sh output); with P4PC_TTY_FLIP=1 every game line carries "[f<flip>] " and the timing report below works.

The stretch starts at the first line equal to --from (default '!!!!!!!asa seq') and ends at the first later line equal to --to (default 'procedure start <f007_002_init>').
Numbers standing alone and 0x values are normalised (addresses, counters). Port-only chatter (p4pc:, p4diag, [state ...], [input_script] ...) is dropped by prefix.

--values: also list the aligned lines whose numbers differ (a line both sides print with another event id, time or count: `TIME[5]` against `TIME[1]`); addresses, floats and per-run values are masked.

--timing: for the lines both sides print, align them by event (difflib on the text) and compare the TIME between consecutive events: retail's frame numbers are p4hook vsyncs
counted from its own start, the port's are its flips counted from process start, so only differences (deltas) mean anything. The report gives the first aligned event of each side,
the scale (retail frames per port flip over the whole stretch and the median over event pairs: the two clocks need not tick at the same rate) and every gap where retail took
more than the scaled port delta by --timing-min frames (default 30): a load that retail does through the disc and the IOP, a wait the port does not have, or a real difference.
Exit status: 0 identical, 1 differing blocks, 2 stretch not found.
"""
import re, sys, difflib, collections, json, statistics

PORT_SKIP = re.compile(r"^(p4pc|p4diag|p4gl|p4cr|\[state|\[input_script|\[mes|\[task|\[enemies|\[scene|\[hero|  p4|lrun|\s+at |libpng|p4audio|p4snd|audio|SDL|WARNING|warning|mxcsr|p3pc|\[p4)")
STAMP = re.compile(r"^\[f(\d+)\] ")


def norm(s):
    s = s.replace("\x1a", "").strip()
    s = re.sub(r"=\s*B?-?[0-9a-fA-F]+\b(?:\.\d+)?", "=N", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*=\s*", "=", s)
    s = re.sub(r"^\S*end <", "end <", s) if re.match(r"^\S+end <", s) else s
    s = re.sub(r"%[0-9.]*[dfxus]", "N", s)
    s = re.sub(r"(?<==)\s*[0-9a-fA-F]{4,}\b", "N", s)
    s = re.sub(r"(?<=id=)[0-9a-fA-F]+", "N", s)
    s = re.sub(r"0x[0-9a-fA-F]+", "N", s)
    s = re.sub(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])", "N", s)
    # the task-tree dump (`%s+-%s [%d]`): retail's string arguments are not decoded (pfdecode reads only a1), the port prints names: compare the shape (depth), not the name
    s = re.sub(r"^((?:\| )*)(?:N|%s)?\+-.*\[N?\]$", r"\1+-X [N]", s)
    return s


def split_glued(items):
    """items are (normalised text, stamp, raw text); a line that glues a `[file.c:123]` tag to the next text is two lines"""
    out = []
    for x, st, raw in items:
        m = re.match(r"^(\[[\w./]+:[^\]]*\])(.+)$", x)
        if m:
            mr = re.match(r"^(\[[\w./]+:[^\]]*\])(.*)$", raw)
            r1, r2 = (mr.group(1), mr.group(2)) if mr else (raw, raw)
            out += [(m.group(1), st, r1), (m.group(2), st, r2)]
        else:
            out.append((x, st, raw))
    return out


# The script runner prints the name of a finished procedure / task with a bare `%s` (0035be58) right before `end <NAME>`; its argument is a heap buffer, so retail's decoded text is what the
# starting savestate held at that address (stale: '', 'collis sphere', binary). Both sides' line becomes the token <name> (the port prints it glued to the next line: split_name).
NAME_RA = "0035be58"


def retail_lines(path):
    out = []
    for l in open(path, errors="replace"):
        m = re.match(r"f\s*(\d+) ra=([0-9a-f]+) (.*)$", l.rstrip("\n"))
        if m:
            try:
                t = eval(m.group(3))
            except Exception:
                t = m.group(3)
            if m.group(2) == NAME_RA:
                out.append(("<name>", int(m.group(1)), "<name>"))
            else:
                out.append((norm(t), int(m.group(1)), t.strip()))
    return out


def port_lines(path, after=None):
    out = []
    started = after is None
    for l in open(path, errors="replace"):
        if not started:
            started = after in l
            continue
        l = l.rstrip("\n").rstrip("\r")
        if not l.strip():
            continue
        m = STAMP.match(l)
        stamp = int(m.group(1)) if m else None
        if m:
            l = l[m.end():]
        if PORT_SKIP.match(l):
            continue
        mg = re.match(r"^(.+?)(end <.*>)\s*$", l.replace("\x1a", ""))
        if mg and mg.group(1).strip():
            out.append(("<name>", stamp, "<name>"))
            l = mg.group(2)
        out.append((norm(l), stamp, l.replace("\x1a", "").strip()))
    return out


STRUCT = re.compile(r"^(procedure start <|start <|end <|!!!!!!!asa seq|## NO EVENT ##|Scene data load|brfUpdateFriendEquip|free local int|itfMesMng)")


def structural(items):
    return [it for it in items if it[0] and STRUCT.match(it[0])]


def cut(items, a, b):
    i = next((k for k, it in enumerate(items) if it[0] == a), None)
    if i is None:
        return None
    j = next((k for k in range(i + 1, len(items)) if items[k][0] == b), len(items) - 1)
    return items[i:j + 1]


# a gap that ends at one of these waited for a button press: retail's tape and the port's `talk` press at different moments, so it says nothing about the game's timing
INPUT_BOUND = re.compile(r"^(itfMesMngRequestMessage|push kai page|ok button|\[fclBankManager|itfMesMngChangeWindowType|itfMesMngInitialize|itfPnl|open message request|BankNo|OPEN$|CLOSE$|END$)")


# Values: the numbers of a line that two sides print the same way are game data (event ids, times, counts): norm() hides them (so that addresses and counters do not differ), `value_key` keeps
# every number below 0x100000 except those named here: an address-like or per-run value (model handles, task addresses, floats) that differs legitimately
VALUE_MASK = re.compile(r"(%f|hModel=|delete model data =|addr|ADDR|0x[0-9a-fA-F]+|\bx=|\by=|\bz=|\+-.*\[\d+\]$|path bezier|kyori|fclBankManager\.c:|\bmc\.c:)")


def value_key(raw, mask=False):
    """the raw text with every number >= 0x100000 or float, and any line VALUE_MASK names, reduced to N; zero padding removed (retail's decoded `%03d` loses its width)"""
    raw = re.sub(r"^\S*(end <)", r"\1", raw.strip()) if re.match(r"^\S+end <", raw.strip()) else raw     # `%s` printed without a newline in front of `end <NAME>`
    if mask or VALUE_MASK.search(raw):
        return norm(raw)
    def one(m):
        t = m.group(0)
        if "." in t:
            return "N"
        v = int(t)
        return t if v < 0x100000 else "N"
    t = re.sub(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])", one, raw)
    t = re.sub(r"(?<=[:\[=\s])0+(\d)", r"\1", t)       # zero padding
    return re.sub(r"\s+", " ", t.replace("\x1a", "")).strip()


def value_diffs(R, P, ops_equal, limit=25):
    """aligned lines (equal under norm) whose numbers differ under value_key: [(retail stamp, port stamp, retail raw, port raw)]"""
    out = []
    for i1, i2, j1, j2 in ops_equal:
        for k in range(i2 - i1):
            a, b = R[i1 + k], P[j1 + k]
            mask = bool(VALUE_MASK.search(a[2]) or VALUE_MASK.search(b[2]))       # a line one side prints as `%f` (undecoded) is masked on both
            if value_key(a[2], mask) != value_key(b[2], mask):
                out.append((a[1], b[1], a[2], b[2]))
    return out


def timing(R, P, ops_equal, tmin, maxrows):
    """pairs: aligned equal lines with a stamp on both sides -> (report lines, summary dict). Gaps that end at a line the game prints after a button press (INPUT_BOUND)
    are not timing evidence and are left out of the scale and the gap list (counted)"""
    pairs = []
    for i1, i2, j1, j2 in ops_equal:
        for k in range(i2 - i1):
            rf, pf = R[i1 + k][1], P[j1 + k][1]
            if rf is not None and pf is not None:
                pairs.append((rf, pf, R[i1 + k][0]))
    if len(pairs) < 3:
        return ["  timing: fewer than 3 aligned lines with stamps on both sides (is P4PC_TTY_FLIP=1 set for the port run?)"], {"pairs": len(pairs)}
    r0, p0 = pairs[0][0], pairs[0][1]
    span_r, span_p = pairs[-1][0] - r0, pairs[-1][1] - p0
    deltas = [((b[0] - a[0]), (b[1] - a[1])) for a, b in zip(pairs, pairs[1:])]
    bound = [bool(INPUT_BOUND.match(b[2])) for a, b in zip(pairs, pairs[1:])]
    ratios = [dr / dp for (dr, dp), ib in zip(deltas, bound) if dp >= 5 and not ib]
    local = statistics.median(ratios) if ratios else (span_r / span_p if span_p else 1.0)
    whole = span_r / span_p if span_p else 0.0
    lines = ["  timing: %d aligned events; first: retail frame %d, port flip %d; last: retail +%d frames, port +%d flips" % (len(pairs), r0, p0, span_r, span_p),
             "  scale: %.3f retail frames per port flip over the whole stretch, %.3f median over %d event pairs that waited for no button" % (whole, local, len(ratios))]
    rows = []
    for (a, b), (dr, dp), ib in zip(zip(pairs, pairs[1:]), deltas, bound):
        excess = dr - local * dp
        if abs(excess) >= tmin and not ib:
            rows.append((excess, a, b, dr, dp))
    lines.append("  %d of %d gaps (%d end at a line printed after a button press: left out) differ by %d frames or more from %.2f x the port's flips (a negative one: the port took longer):" % (len(rows), len(deltas), sum(bound), tmin, local))
    for excess, a, b, dr, dp in rows[:maxrows]:
        lines.append("      %+7.0f  retail +%-5d port +%-5d flips  after '%s'  ->  '%s'  (retail f%d, port flip %d)" % (excess, dr, dp, a[2][:40], b[2][:48], b[0], b[1]))
    drift = sum(dr - local * dp for (dr, dp), ib in zip(deltas, bound) if not ib)
    lines.append("  retail minus %.2f x port over the gaps that waited for no button: %+.0f frames in all (what the loads of retail's disc and IOP add, plus any real difference)" % (local, drift))
    return lines, {"pairs": len(pairs), "scale_whole": whole, "scale_median": local, "gaps": len(rows), "drift": drift}


def compare(retail, ports, opt, flags):
    a, b = opt.get("--from", "!!!!!!!asa seq"), opt.get("--to", "procedure start <f007_002_init>")
    Rfull = cut(split_glued([x for x in retail_lines(retail) if x[0]]), a, b)
    res = []
    for port in ports:
        P = cut(split_glued([x for x in port_lines(port, opt.get("--after")) if x[0]]), a, b)
        if Rfull is None or P is None:
            res.append((port, None, ["%s: stretch not found (retail %s, port %s)" % (port, Rfull is not None, P is not None)], {}))
            continue
        R = Rfull
        if "--structural" in flags:
            R, P = structural(R), structural(P)
        Rt, Pt = [it[0] for it in R], [it[0] for it in P]
        rv, pv = set(Rt), set(Pt)
        pv_only = collections.Counter(x for x in Pt if x not in rv)
        rv_only = collections.Counter(x for x in Rt if x not in pv)
        sm = difflib.SequenceMatcher(None, Rt, Pt, autojunk=False)
        ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
        name = opt.get("--name", port) if len(ports) == 1 else port
        out = ["%s: retail %d lines, port %d lines, similarity %.4f, %d differing blocks" % (name, len(R), len(P), sm.ratio(), len(ops))]
        for tag, i1, i2, j1, j2 in ops[:int(opt.get("--max", 25))]:
            out.append("  %s: retail[%d:%d] port[%d:%d]" % (tag, i1, i2, j1, j2))
            for x in Rt[i1:i2][:4]:
                out.append("      - retail: " + x[:110])
            for x in Pt[j1:j2][:4]:
                out.append("      + port  : " + x[:110])
        out.append("  retail-only vocabulary: %d  port-only vocabulary: %d" % (len(rv_only), len(pv_only)))
        for x, n in pv_only.most_common(8):
            out.append("      port-only x%d: %s" % (n, x[:100]))
        for x, n in rv_only.most_common(8):
            out.append("      retail-only x%d: %s" % (n, x[:100]))
        info = {"retail": len(R), "port": len(P), "similarity": sm.ratio(), "blocks": len(ops)}
        if "--values" in flags:
            eq = [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag == "equal"]
            vd = value_diffs(R, P, eq)
            out.append("  %d aligned lines print other numbers than retail (event ids, times, counts; addresses and floats are masked):" % len(vd))
            for rs, ps, ra, pa in vd[:int(opt.get("--max", 25))]:
                out.append("      retail f%s %r   port [f%s] %r" % (rs, ra[:70], ps, pa[:70]))
            info["value_diffs"] = len(vd)
        if "--timing" in flags:
            eq = [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag == "equal"]
            tl, ti = timing(R, P, eq, int(opt.get("--timing-min", 30)), int(opt.get("--max", 25)))
            out += tl
            info["timing"] = ti
        res.append((name, len(ops), out, info))
    return res


def main():
    argv = sys.argv[1:]
    args = [x for x in argv if not x.startswith("--")]
    opt = {x.split("=", 1)[0]: x.split("=", 1)[1] for x in argv if x.startswith("--") and "=" in x}
    flags = {x for x in argv if x.startswith("--") and "=" not in x}
    if len(args) < 2:
        print(__doc__)
        return 2
    res = compare(args[0], args[1:], opt, flags)
    if "--json" in flags:
        print(json.dumps([{"port": n, "blocks": b, "info": i} for n, b, _, i in res], indent=1))
    else:
        for _, _, out, _ in res:
            print("\n".join(out))
    if any(b is None for _, b, _, _ in res):
        return 2
    return 0 if all(b == 0 for _, b, _, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
