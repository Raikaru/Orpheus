#!/usr/bin/env python3
"""P3 data objects that the retail code only ever takes the address of: tools/p3/data/ghidra_arrays.tsv (addresses only).

    python tools/p3/ghidra_arrays.py --p3-asm P3/asm/code1.s [--out tools/p3/data/ghidra_arrays.tsv]

A Ghidra draft (decomp src/rw/*.c) names `DAT_0095edf0` for both a variable read by `lw` and an array whose address `addiu` forms; a cast `(u8 *)DAT_0095edf0`
then means a different thing in each case. In the retail asm an object whose every reference is `addiu rt, rs, %lo(D_x)` (never a load or store at %lo(D_x)(rs))
is an array/struct: the mirror (tools/gen_port.py ghidra_code_pointers) uses its address, not its first word, in the enabled drafts.
"""
import argparse
import collections
import re
from pathlib import Path

HILO = re.compile(r"%lo\((\w+)\)")
INS = re.compile(r"\s*/\* \w+ [0-9A-F]{8} [0-9A-F]{8} \*/\s*(\w+)\s+(.*)")
NAME = re.compile(r"^(?:D|DAT)_([0-9A-Fa-f]{8})$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p3-asm", required=True)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "data" / "ghidra_arrays.tsv"))
    a = ap.parse_args()
    kinds = collections.defaultdict(set)
    with open(a.p3_asm, "r", errors="replace") as f:
        for line in f:
            m = INS.match(line)
            if not m:
                continue
            op, rest = m.group(1), m.group(2)
            for h in HILO.finditer(rest):
                n = NAME.match(h.group(1))
                if n:
                    kinds[int(n.group(1), 16)].add("A" if op in ("addiu", "daddiu") else "V")
    arrays = sorted(a4 for a4, k in kinds.items() if k == {"A"})
    Path(a.out).write_text("# P3 data addresses referenced only by address-forming %lo() (addiu): arrays/structs, not variables (addresses only)\n"
                           + "".join("%08x\n" % x for x in arrays), encoding="utf-8")
    print(f"ghidra_arrays: {len(arrays)} address-only objects of {len(kinds)}")


if __name__ == "__main__":
    main()
