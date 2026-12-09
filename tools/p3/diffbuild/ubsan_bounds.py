#!/usr/bin/env python3
"""ubsan_bounds.py OUTFILE... : the array-bounds reports of UBSan runs (diffbuild `ubsan` builds, docs/p3/bug-classes.md class 22c), one row per source location with every index seen.

The runtime prints one report per location, so the rows are the distinct sites; `indices` are the out-of-range subscripts met (e.g. 8 and 15 on an `HSfdCueEntry[8]`: the cue table the decomp declared with half the
entries retail has), `routes` the runs (the part of the file name after `ubsan`) that met it.  tools/p3/audit_bounds.py is the static counterpart (compiler-visible sites); the two lists joined are the census of
class 24: a site both see is an access the optimiser can already exploit AND that the game makes.

    python tools/p3/diffbuild/ubsan_bounds.py remote-ub-ubsan-*.out > bounds_runtime.tsv
"""
import collections
import re
import sys

RT = re.compile(r"^(?:/\S+?)?/gen/decomp/src/(.+?):(\d+):(\d+): runtime error: index (-?\d+) out of bounds for type '([^']+)'")


def main():
    sites = collections.OrderedDict()
    for f in sys.argv[1:]:
        tag = re.sub(r"^.*ubsan[A-Z]?-?", "", f.replace("\\", "/").rsplit("/", 1)[-1]).split(".")[0]
        for ln in open(f, encoding="utf-8", errors="replace"):
            m = RT.match(ln)
            if not m:
                continue
            key = (m.group(1), int(m.group(2)), int(m.group(3)), m.group(5))
            e = sites.setdefault(key, {"idx": set(), "routes": set()})
            e["idx"].add(int(m.group(4)))
            e["routes"].add(tag)
    print("file\tline\tcol\ttype\tindices\troutes")
    for (path, line, col, ty), e in sorted(sites.items()):
        print("%s\t%d\t%d\t%s\t%s\t%s" % (path, line, col, ty, ",".join(map(str, sorted(e["idx"]))), ",".join(sorted(e["routes"]))))
    print("# %d distinct locations, %d units" % (len(sites), len({k[0] for k in sites})), file=sys.stderr)


if __name__ == "__main__":
    main()
