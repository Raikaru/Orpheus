#!/usr/bin/env python3
"""Compare the step lines of two runs of one input script (docs/p3/INPUT-SCRIPTS.md): did both finish the same steps, and how many flips apart.

    python compare.py A.out B.out [--final]

Prints the first step that differs in text or is missing, the largest and the final flip difference, and whether both runs ended the same way (`exit N` / DONE / FAIL).
Exit code 0 when both finished every step of the shorter run in the same order and ended alike, 1 otherwise.
"""
import re
import sys

STEP = re.compile(r"^\[input_script\] line \d+ ok flip=(\d+) waited=(\d+): (.*)$")
END = re.compile(r"^\[input_script\] (exit \d+|DONE)|^p4pc: INPUT_SCRIPT FAIL (.*)")


def read(path):
    steps, end = [], "no end"
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        m = STEP.match(line)
        if m:
            steps.append((int(m.group(1)), m.group(3)))
            continue
        m = END.match(line)
        if m and end == "no end":
            end = m.group(1) or ("FAIL " + m.group(2))
    return steps, end


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    a, ea = read(args[0])
    b, eb = read(args[1])
    n = min(len(a), len(b))
    bad = None
    worst = 0
    for i in range(n):
        if a[i][1] != b[i][1]:
            bad = i
            break
        worst = max(worst, abs(a[i][0] - b[i][0]))
    print(f"{args[0]}: {len(a)} steps, end {ea!r}, last flip {a[-1][0] if a else '-'}")
    print(f"{args[1]}: {len(b)} steps, end {eb!r}, last flip {b[-1][0] if b else '-'}")
    if bad is not None:
        print(f"DIFFER at step {bad}: {a[bad][1]!r} vs {b[bad][1]!r}")
        sys.exit(1)
    first = next((i for i in range(n) if a[i][0] != b[i][0]), None)
    print(f"same {n} steps in the same order; largest flip difference {worst}" +
          ("" if first is None else f"; first step that differs in flips: {first} ({a[first][1]!r}: {a[first][0]} vs {b[first][0]})") +
          (f"; final {a[n - 1][0] - b[n - 1][0]:+d}" if n else ""))
    ok = len(a) == len(b) and ea == eb
    print("ended alike" if ok else f"ENDED DIFFERENTLY: {ea!r} / {eb!r}, steps {len(a)} / {len(b)}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
