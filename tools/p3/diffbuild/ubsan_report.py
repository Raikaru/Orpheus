#!/usr/bin/env python3
"""ub-ubsan.py OUTFILE... : classify the UBSan reports of runs (one report per source location is printed by the runtime), merge the runs, count by class."""
import collections
import re
import sys

RT = re.compile(r"^(\S+?):(\d+):(\d+): runtime error: (.*)$")
import os
SRC_ROOT = os.environ.get("DIFFBUILD_DECOMP_SRC", "decomp/src").rstrip("/") + "/"


def classify(msg):
    m = msg
    if m.startswith("signed integer overflow"):
        return "signed-integer-overflow"
    if m.startswith("unsigned integer overflow"):
        return "unsigned-integer-overflow"
    if m.startswith("negation of"):
        return "negation-overflow"
    if m.startswith("shift exponent") and "negative" in m:
        return "shift-exponent-negative"
    if m.startswith("shift exponent"):
        return "shift-exponent-too-large"
    if m.startswith("left shift of negative"):
        return "shift-base-negative"
    if m.startswith("left shift of"):
        return "shift-base-overflow"
    if m.startswith("index ") and "out of bounds" in m:
        return "array-bounds"
    if "misaligned address" in m:
        return "misaligned"
    if m.startswith("load of value") and "bool" in m:
        return "invalid-bool"
    if m.startswith("load of value"):
        return "invalid-enum"
    if "null pointer passed" in m:
        return "nonnull-arg"
    if "null pointer" in m:
        return "null-deref/offset"
    if m.startswith("applying non-zero offset") or m.startswith("pointer index expression") or "pointer overflow" in m or "applying zero offset" in m:
        return "pointer-overflow"
    if "division by zero" in m or "divided by zero" in m:
        return "division-by-zero"
    if "outside the range of representable values" in m:
        return "float-cast-overflow"
    if "variable length array" in m:
        return "vla-bound"
    if "call to function" in m or "through pointer to incorrect function type" in m:
        return "function-type"
    if "address" in m and ("insufficient space" in m or "object" in m):
        return "object-size/type-mismatch"
    if m.startswith("store to") or m.startswith("load of") or m.startswith("member access") or m.startswith("member call") or m.startswith("reference binding"):
        return "type-mismatch"
    return "other"


_fcache = {}


def func_of(path, line):
    rel = path.split("/gen/decomp/src/")[-1] if "/gen/decomp/src/" in path else None
    if rel is None:
        return "?"
    lines = _fcache.get(rel)
    if lines is None:
        try:
            lines = _fcache[rel] = open(SRC_ROOT + rel, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            lines = _fcache[rel] = []
    for i in range(min(line, len(lines)) - 1, -1, -1):
        l = lines[i]
        if re.match(r"^[A-Za-z_][\w\s\*]*\b(\w+)\(", l) and not l.rstrip().endswith(";"):
            m = re.search(r"(\w+)\(", l)
            return m.group(1)
    return "?"


def main():
    seen = {}
    for f in sys.argv[1:]:
        for l in open(f, encoding="utf-8", errors="replace"):
            m = RT.match(l.rstrip("\n"))
            if not m:
                continue
            path, line, col, msg = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            key = (path, line, col, classify(msg))
            if key not in seen:
                seen[key] = (msg, f)
    byclass = collections.defaultdict(list)
    for (path, line, col, cls), (msg, f) in seen.items():
        byclass[cls].append((path.split("/gen/decomp/src/")[-1], line, col, msg))
    total = sum(len(v) for v in byclass.values())
    print("distinct locations: %d" % total)
    for cls, v in sorted(byclass.items(), key=lambda kv: -len(kv[1])):
        units = len({x[0] for x in v})
        print("%-28s %5d locations in %d units" % (cls, len(v), units))
    if "-v" in sys.argv:
        pass


if __name__ == "__main__":
    sys.argv = [a for a in sys.argv if a != "-v"] if False else sys.argv
    main()
