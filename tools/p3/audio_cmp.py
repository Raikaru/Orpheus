#!/usr/bin/env python3
"""Compare two audio dumps (P4PC_AUDIO_DUMP WAVs: 48 kHz stereo 16-bit) sample for sample.

    python tools/p3/audio_cmp.py A.wav B.wav [--clusters]

Prints the number of frames compared (the shorter file's), the number of differing samples, the first differing frame, and with --clusters
the runs of differing frames (gaps over 4800 frames, 0.1 s, start a new run). A run with P4PC_TURBO=1 (the virtual clock) renders audio per
VBLANK period, so two runs of one binary and route are bit-identical and any difference is a difference of the code under test.
Exit status: 0 identical over the common length, 1 different, 2 usage.
"""
import sys

import numpy as np


def load(path):
    return np.memmap(path, dtype=np.int16, mode="r", offset=44)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    x, y = load(argv[1]), load(argv[2])
    n = min(len(x), len(y)) // 2 * 2
    chunk = 1 << 20
    first = None
    ndiff = 0
    runs = []
    for s in range(0, n, chunk):
        e = min(s + chunk, n)
        idx = np.nonzero(x[s:e] != y[s:e])[0]
        if len(idx) == 0:
            continue
        ndiff += len(idx)
        frames = (s + idx) // 2
        if first is None:
            first = int(frames[0])
        for f in frames:
            f = int(f)
            if runs and f - runs[-1][1] <= 4800:
                runs[-1][1] = f
                runs[-1][2] += 1
            else:
                runs.append([f, f, 1])
    print("frames compared %d differing samples %d first diff frame %s" % (n // 2, ndiff, first))
    if "--clusters" in argv:
        for a, b, c in runs:
            print("frames %d..%d (%.2fs..%.2fs) %d differing samples" % (a, b, a / 48000, b / 48000, c))
        print("%d runs" % len(runs))
    return 1 if ndiff else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
