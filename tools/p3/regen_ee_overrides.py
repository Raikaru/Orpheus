#!/usr/bin/env python3
"""Regenerate the literal translations in overrides/ (tools/p3/mips2c_ee.py) from every tools/mips2c/p3_*.spec.

    python tools/p3/regen_ee_overrides.py [--elf SLUS_216.21]

The retail executable is a runtime input, never committed: --elf, $P3_ELF, the copy the loader keeps (~/.local/share/Orpheus/Persona3FES/SLUS_216.21) or the
decomp's build/SLUS_216.21 next to the submodule's private working copy. The generated files carry the LicenseRef-reconstructed header and are not edited by hand.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CANDIDATES = [
    os.environ.get("P3_ELF", ""),
    str(Path.home() / ".local/share/Orpheus/Persona3FES/SLUS_216.21"),
    str(Path.home() / ".local/share/p3pc/Persona3FES/SLUS_216.21"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", default="")
    a = ap.parse_args()
    elf = next((c for c in [a.elf] + CANDIDATES if c and Path(c).is_file()), None)
    if elf is None:
        sys.exit("regen_ee_overrides: no SLUS_216.21 (pass --elf or set P3_ELF)")
    specs = sorted((ROOT / "tools" / "mips2c").glob("p3_*.spec"))
    bad = 0
    for spec in specs:
        r = subprocess.run([sys.executable, str(ROOT / "tools/p3/mips2c_ee.py"), "--elf", elf, "--spec", str(spec), "--out-dir", str(ROOT / "overrides")])
        bad += r.returncode != 0
    print(f"regen_ee_overrides: {len(specs)} spec(s), ELF {elf}; {bad} with functions the translator could not do", file=sys.stderr)


if __name__ == "__main__":
    main()
