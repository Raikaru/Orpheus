#!/usr/bin/env python3
"""Regenerate the Persona 3 build configuration that is a pure function of the decomp checkout.

    python tools/p3/gen_config.py [--decomp decomp]

writes config/units.txt (every translation unit of the decomp: `srcunits.unit_sources()`, i.e. the .c files that are not
`#include`d parts of another). Exclusions with reasons live in config/excluded_units.txt (hand-maintained).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=str(ROOT / "decomp"))
    a = ap.parse_args()
    decomp = Path(a.decomp).resolve()
    sys.path.insert(0, str(decomp / "tools"))
    import srcunits  # noqa: E402  (the decomp's own unit rule)
    units = sorted(p.relative_to(srcunits.REPO).as_posix() for p in srcunits.unit_sources())
    out = ["# Translation units of the Persona 3 decomp (python tools/p3/gen_config.py): its tools/srcunits.py rule, i.e. every",
           "# src/**/*.c that is not an `#include`d part of another unit. config/excluded_units.txt removes the ones this build skips."]
    out += units
    (ROOT / "config/units.txt").write_text("\n".join(out) + "\n", newline="\n")
    print(f"config/units.txt: {len(units)} units")


if __name__ == "__main__":
    main()
