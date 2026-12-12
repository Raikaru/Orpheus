#!/usr/bin/env python3
"""Compare the rewriter's census baselines of two targets rule by rule (docs/platform/linux.md "The census"):

    python tools/p3/census_compare.py config/port64l_census.txt config/port64w_census.txt [--names A B] [--rules] [--units]

A baseline row is `unit<TAB>rule=count ...` (tools/port64/unit64.py report --census-refresh). The report says, per rule, in how many units and in how many applications the
two targets differ, and the five units with the largest difference, so that the rows of a new target can be reviewed against the targets that are already proved: the rules whose
count depends on the target's ABI (LP64 against LLP64, System V against AAPCS64 / Windows x64 struct passing, a float converted to an unsigned type) are expected to move,
and everything else (the pointer reads and stores, the retail-data references, the layout assertions of a unit) is the mirror's own and must not.
"""
import argparse
import collections
import sys
from pathlib import Path


def read(path):
    """-> (clang major, {unit: {rule: count}}): the first (full) section of the file; a `patch` section for another major is not read"""
    major, rows, section = None, {}, None
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("# clang-major:"):
            major = ln.split(":", 1)[1].strip() if major is None else major
            continue
        if not ln.strip() or ln.startswith("#"):
            continue
        if ln.startswith("patch"):
            break
        unit, _, rest = ln.partition("\t")
        rows[unit] = {k: int(v) for k, _, v in (w.rpartition("=") for w in rest.split())} if rest else {}
    return major, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--names", nargs=2, default=None)
    ap.add_argument("--rules", action="store_true", help="every rule's row, not only the rules that differ")
    ap.add_argument("--units", action="store_true", help="every unit that differs and the rules that differ in it")
    a = ap.parse_args()
    na, nb = a.names or (Path(a.a).stem, Path(a.b).stem)
    ma, ra = read(a.a)
    mb, rb = read(a.b)
    print("%s: clang %s, %d units, %d rule applications" % (na, ma, len(ra), sum(sum(r.values()) for r in ra.values())))
    print("%s: clang %s, %d units, %d rule applications" % (nb, mb, len(rb), sum(sum(r.values()) for r in rb.values())))
    only_a, only_b = sorted(set(ra) - set(rb)), sorted(set(rb) - set(ra))
    if only_a or only_b:
        print("units only in %s: %s" % (na, ", ".join(only_a) or "-"))
        print("units only in %s: %s" % (nb, ", ".join(only_b) or "-"))
    stat = collections.defaultdict(lambda: [0, 0, 0, 0, []])   # rule -> units differing, sum a, sum b, units having it in either, [(|d|, unit, ca, cb)]
    for u in sorted(set(ra) & set(rb)):
        for rule in set(ra[u]) | set(rb[u]):
            ca, cb = ra[u].get(rule, 0), rb[u].get(rule, 0)
            s = stat[rule]
            s[1] += ca
            s[2] += cb
            s[3] += 1
            if ca != cb:
                s[0] += 1
                s[4].append((abs(ca - cb), u, ca, cb))
    print()
    print("%-38s %7s %9s %9s %7s" % ("rule", "units~", na[:9], nb[:9], "units"))
    for rule in sorted(stat, key=lambda r: (-stat[r][0], r)):
        s = stat[rule]
        if not a.rules and s[0] == 0:
            continue
        print("%-38s %7d %9d %9d %7d   %s" % (rule, s[0], s[1], s[2], s[3], ", ".join("%s %d/%d" % (u.rsplit("/", 1)[-1], ca, cb) for _d, u, ca, cb in sorted(s[4], reverse=True)[:4])))
    differing = sum(1 for u in set(ra) & set(rb) if ra[u] != rb[u])
    print("\n%d of %d common units have a row that differs" % (differing, len(set(ra) & set(rb))))
    if a.units:
        for u in sorted(set(ra) & set(rb)):
            d = {r: (ra[u].get(r, 0), rb[u].get(r, 0)) for r in set(ra[u]) | set(rb[u]) if ra[u].get(r, 0) != rb[u].get(r, 0)}
            if d:
                print("%s: %s" % (u, " ".join("%s=%d/%d" % (r, x, y) for r, (x, y) in sorted(d.items()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
