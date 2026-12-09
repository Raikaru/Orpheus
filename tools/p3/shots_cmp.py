#!/usr/bin/env python3
"""shots_cmp.py TAG_A TAG_B [SHOTS_DIR]: compare the captures of two runs pixel by pixel.

Pairs shots/remote-<A>_<flip>.png with remote-<B>_<flip>.png for every flip both runs captured; prints the number compared, the identical ones and, for each
difference, the flip, the number of differing pixels, the bounding box and the largest channel difference. Exit 0 when every pair is identical (and the sets match).
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def shots(d, tag):
    out = {}
    for p in list(Path(d).glob("remote-%s_*.png" % tag)) + list(Path(d).glob("local-%s_*.png" % tag)):
        m = re.fullmatch(r"(?:remote|local)-%s_(\d+)\.png" % re.escape(tag), p.name)
        if m:
            out[int(m[1])] = p
    return out


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    d = argv[3] if len(argv) > 3 else "."
    a, b = shots(d, argv[1]), shots(d, argv[2])
    both = sorted(set(a) & set(b))
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    same = 0
    bad = []
    for f in both:
        x = np.asarray(Image.open(a[f]).convert("RGB"), dtype=np.int16)
        y = np.asarray(Image.open(b[f]).convert("RGB"), dtype=np.int16)
        if x.shape != y.shape:
            bad.append((f, "shape %s vs %s" % (x.shape, y.shape)))
            continue
        diff = np.abs(x - y)
        mask = diff.any(axis=2)
        n = int(mask.sum())
        if n == 0:
            same += 1
            continue
        ys, xs = np.nonzero(mask)
        bad.append((f, "%d px differ, box x %d..%d y %d..%d, max channel delta %d" % (n, xs.min(), xs.max(), ys.min(), ys.max(), diff.max())))
    print("%s vs %s: %d pairs, %d identical, %d different; only in %s: %d, only in %s: %d" % (argv[1], argv[2], len(both), same, len(bad), argv[1], len(only_a), argv[2], len(only_b)))
    for f, msg in bad:
        print("  flip %d: %s" % (f, msg))
    if only_a or only_b:
        print("  only-A flips: %s  only-B flips: %s" % (only_a[:20], only_b[:20]))
    return 0 if not bad and not only_a and not only_b else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
