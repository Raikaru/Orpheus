#!/usr/bin/env python3
"""heapcmp.py A.out B.out [--from-flip N]: compare the guest heap's allocation SEQUENCE of two runs (docs/p3/bug-classes.md class 25).

Needs the runs' stdout/stderr with `P4PC_PROFILE_SPANS=1` (the existing `PROF-SPAN ... heap.malloc|calloc|realloc|free` records of src/platform/ee_heap.c: no
rebuild, no effect on the game) and `P4PC_INPUT_STATE_LOG=1` (the `[state flip=N ...]` lines give each record an approximate flip). It prints

  * the number of heap operations of each run, and how many of them are `malloc X -> A` immediately followed by `free A` (a balanced pair: the port's and the game's
    scratch blocks, whose count varies with timing and leaves the heap as it was; they are removed before the comparison);
  * the first operation whose KIND or RESULT ADDRESS differs (the sequence the allocator saw), with the 8 before and 12 after;
  * the requests whose SIZE differs although the kind and the address are equal (the port's own allocations: a struct with host pointers is 36 bytes on i386 and 40 on
    x86-64; when two sizes round to the same chunk the heap does not notice).

Exit status 0 when the normalised sequences are equal, 1 when they differ.
"""
import argparse
import collections
import re
import sys


def load(path):
    ops = []
    flip = 0
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith("[state"):
                m = re.match(r"\[state flip=(\d+)", line)
                if m:
                    flip = int(m.group(1))
                continue
            if not line.startswith("PROF-SPAN"):
                continue
            f = line.split()
            if len(f) < 8 or not f[4].startswith("heap."):
                continue
            # op, requested (malloc size / calloc count / realloc size), result, detail (free/realloc: the pointer; calloc: the size), flip
            ops.append((f[4][5:], int(f[5]), int(f[6]), int(f[7], 16), flip))
    return ops


def normalise(ops):
    out, pairs = [], 0
    for o in ops:
        if o[0] == "free" and out and out[-1][0] in ("malloc", "calloc") and out[-1][2] == o[3]:
            out.pop()
            pairs += 1
            continue
        out.append(o)
    return out, pairs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--from-flip", type=int, default=0, help="ignore operations before this flip of the first run (state-log flips are approximate)")
    args = ap.parse_args()
    a_all, b_all = load(args.a), load(args.b)
    a, pa = normalise(a_all)
    b, pb = normalise(b_all)
    print("%s: %d heap ops, %d balanced malloc+free pairs removed -> %d" % (args.a, len(a_all), pa, len(a)))
    print("%s: %d heap ops, %d balanced malloc+free pairs removed -> %d" % (args.b, len(b_all), pb, len(b)))
    n = min(len(a), len(b))
    first = None
    for i in range(n):
        x, y = a[i], b[i]
        if x[0] != y[0] or x[2] != y[2] or (x[0] in ("free", "realloc") and x[3] != y[3]):
            first = i
            break
    sizes = collections.Counter()
    for i in range(first if first is not None else n):
        x, y = a[i], b[i]
        if x[0] == y[0] and x[0] != "free" and (x[1] != y[1] or (x[0] == "calloc" and x[3] != y[3])):
            sizes[(x[0], x[1] if x[0] != "calloc" else x[1] * x[3], y[1] if y[0] != "calloc" else y[1] * y[3])] += 1
    if first is None:
        print("normalised sequences equal over %d operations (%d vs %d in all)" % (n, len(a), len(b)))
    else:
        print("first difference at normalised operation %d (flip ~%d):" % (first, a[first][4]))
        for k in range(max(0, first - 8), min(n, first + 12)):
            print("  %6d %s %s %s" % (k, "=" if a[k][:4] == b[k][:4] else "!", a[k], b[k]))
    if sizes:
        print("requests of different SIZE at the same position and address (kind, size A, size B): count")
        for k, v in sizes.most_common(12):
            print("  %s %d" % (k, v))
    return 0 if first is None and len(a) == len(b) else 1


if __name__ == "__main__":
    sys.exit(main())
