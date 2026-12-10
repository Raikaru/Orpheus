#!/usr/bin/env python3
"""shotcmp.py [--best] REF.png ORPHEUS.png OUT.png: a PCSX2 reference frame against an Orpheus 16:9 picture (docs/p3/WIDESCREEN.md "Proof").

REF is the PNG of p4hook's --gs-at / --timeline (640x480: the 640x448 GS frame, 16:9 content squeezed into the 640 columns, stretched to 480 lines); ORPHEUS is an 853x448 picture of the
same scene. The reference is resized to the Orpheus size (the 16:9 display stretches the 640 columns over the wide target: the same map as the Orpheus canvas). OUT is the reference over the
Orpheus picture over their difference (x3); the line printed is the mean absolute difference (of 255), the share of pixels that differ by more than 32, and the non-black bounding boxes.
With --best, REF may be several files (glob patterns): the one that matches best is used (for scenes whose frame number is not known, such as a movie).
Needs Pillow and NumPy (not part of the build).
"""
import glob
import sys

from PIL import Image, ImageChops
import numpy as np


def bbox(im, thr=24):
    a = np.asarray(im.convert("L")).astype(int)
    ys, xs = np.where(a > thr)
    return None if len(xs) == 0 else (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def compare(ref_path, orp):
    r = Image.open(ref_path).convert("RGB").resize(orp.size, Image.LANCZOS)
    d = ImageChops.difference(r, orp)
    a = np.asarray(d).astype(float)
    return r, d, float(a.mean()), 100.0 * float((a.max(axis=2) > 32).mean())


def main():
    a = sys.argv[1:]
    best = False
    if a and a[0] == "--best":
        best, a = True, a[1:]
    if len(a) < 3:
        print(__doc__)
        return 2
    refs, orp_path, out = a[:-2], a[-2], a[-1]
    orp = Image.open(orp_path).convert("RGB")
    cand = []
    for g in refs:
        cand += sorted(glob.glob(g)) if best else [g]
    pick = min((compare(p, orp) + (p,) for p in cand), key=lambda t: t[2])
    r, d, mad, pct, path = pick
    m = Image.new("RGB", (orp.width, orp.height * 3 + 8), (255, 0, 255))
    m.paste(r, (0, 0))
    m.paste(orp, (0, orp.height + 4))
    m.paste(d.point(lambda v: min(255, v * 3)), (0, 2 * orp.height + 8))
    m.save(out)
    print("ref %s: mean abs diff %.2f, %.1f%% of the pixels differ by more than 32; non-black box: ref %s, orpheus %s" % (path, mad, pct, bbox(r), bbox(orp)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
