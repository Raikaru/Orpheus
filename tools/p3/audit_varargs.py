#!/usr/bin/env python3
"""printf-family calls whose arguments are not what the format string consumes (the class: varargs with floats and integers in the wrong slot).

A variadic callee reads its arguments by the format: `%d` takes one stack word (a `u16` is promoted to int), `%f` takes eight bytes (a `float` is promoted to a double; a soft-double
`u64` is the same eight bytes), `%lld` eight. A call that passes a float for a `%d`, an int for a `%f`, or fewer arguments than the format has makes every later conversion read the
wrong word (`create Personas up to level 1681031168!`). On MIPS the same mistakes sat in registers of one file and mostly read 0; on i386 they shift the stack words.

This reads every call of a variadic function of the mirror (facts: `variadic`), takes the format literal at the position of the last fixed parameter, parses the conversions and
compares them with the kinds the call pushes (`audit_callview` kinds: i, d (a double, or a promoted float), q, sN):

  KIND    a conversion and an argument of another class (an integer for %f, a double for %d, ...)
  COUNT   fewer arguments than conversions
  NOFMT   the format is not a literal (listed with --all)

    python tools/p3/audit_varargs.py --abi <build>/abi [--all] [--tsv out.tsv]
"""
import argparse
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abi_lib as L  # noqa: E402

SPEC = re.compile(r"%(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?(?:\.(?P<prec>\*|\d+))?(?P<len>hh|h|ll|l|L|z|j|t)?(?P<conv>[diouxXcsSpfFeEgGaAn%])")


def split_args(text):
    """the top-level arguments of the call text `name(a, b, c)`"""
    i = text.find("(")
    if i < 0:
        return None
    depth, cur, out, j, instr = 0, [], [], i, None
    while j < len(text):
        c = text[j]
        if instr:
            cur.append(c)
            if c == "\\":
                j += 1
                cur.append(text[j] if j < len(text) else "")
            elif c == instr:
                instr = None
        elif c in "\"'":
            instr = c
            cur.append(c)
        elif c in "([{":
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                out.append("".join(cur).strip())
                return out
            cur.append(c)
        elif c == "," and depth == 1:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        j += 1
    return None


def conversions(fmt):
    out = []
    for m in SPEC.finditer(fmt):
        if m["conv"] == "%":
            continue
        if m["width"] == "*":
            out.append("i")
        if m["prec"] == "*":
            out.append("i")
        c = m["conv"]
        if c in "fFeEgGaA":
            out.append("d")
        elif m["len"] == "ll" and c in "diouxX":
            out.append("q")
        elif c == "n":
            out.append("i")
        else:
            out.append("i")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--tsv", default="")
    a = ap.parse_args()
    F = L.Facts(a.abi, a.decomp)
    rows = []
    n = 0
    for c in F.calls:
        if c["ukind"] != "mirror" or not c.get("variadic") or not c.get("callee"):
            continue
        fixed = c.get("ncallee") or 0
        if fixed < 1 or len(c["args"]) < fixed:
            continue
        n += 1
        parts = split_args(c.get("text", ""))
        if parts is None or len(parts) != len(c["args"]):
            if a.all:
                rows.append(("TRUNC", c, ""))
            continue
        fmt = parts[fixed - 1]
        m = re.fullmatch(r'(?:\(\w[\w ]*\*?\))?\s*((?:"(?:[^"\\]|\\.)*"\s*)+)', fmt)
        if not m:
            if a.all:
                rows.append(("NOFMT", c, fmt[:40]))
            continue
        lit = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1)))
        want = conversions(lit)
        have = [k[0] for k in c["args"][fixed:]]
        bad = None
        if len(have) < len(want):
            bad = "COUNT"
        else:
            for w, h in zip(want, have):
                ok = (w == h) or (w == "d" and h == "q") or (w == "i" and h == "i")
                if not ok:
                    bad = "KIND"
                    break
        if bad:
            rows.append((bad, c, "%r wants %s, call pushes %s" % (lit[:60], "".join(want), "".join(have))))
    cnt = collections.Counter(r[0] for r in rows)
    print("varargs: %d calls of variadic functions with a literal format checked: %s" % (n, dict(cnt)))
    out = open(a.tsv, "w") if a.tsv else None
    for kind, c, why in sorted(rows, key=lambda r: (r[0], r[1]["file"], r[1]["line"])):
        s = "%-5s %s:%d in %s: %s(...): %s" % (kind, F.short(c["file"]), c["line"], c["in"], c["callee"], why)
        print(s)
        if out:
            out.write(s + "\n")


if __name__ == "__main__":
    main()
