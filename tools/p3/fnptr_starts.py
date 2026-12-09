#!/usr/bin/env python3
"""Function starts the decomp's symbol lists do not name but retail data points at (config/retail_fnptr_starts.txt, addresses only).

config/retail_fnptr_words.txt lists every data word whose value is a code address. The tables step patches such a word with the host function (or a logged
trap) only when the value is a function start it knows from the decomp's symbols; a Persona 3 vtable entry for an unnamed asm function (the mfCi
EntryErrFunc at 0x0055E378) stayed a raw retail address, and a call through it ran the MIPS bytes as x86. A value that is the first instruction after a
return (`jr`, its delay slot, optional padding nops), a `j`, or an endless `b .` is a function start. This tool lists them from the retail executable;
the tables step adds them to the starts, so each is a native or a trap.

    python tools/p3/fnptr_starts.py [--elf SLUS_216.21]
"""
import argparse
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CANDIDATES = [
    os.environ.get("P3_ELF", ""),
    str(Path.home() / ".local/share/Orpheus/Persona3FES/SLUS_216.21"),
    str(Path.home() / ".local/share/p3pc/Persona3FES/SLUS_216.21"),
]


def load(elf):
    data = Path(elf).read_bytes()
    phoff = struct.unpack_from("<I", data, 0x1C)[0]
    entsize, num = struct.unpack_from("<HH", data, 0x2A)
    segs = []
    for i in range(num):
        t, off, va, _pa, fs, _ms, _fl, _al = struct.unpack_from("<IIIIIIII", data, phoff + i * entsize)
        if t == 1:
            segs.append((va, off, fs))

    def word(a):
        for va, off, fs in segs:
            if va <= a < va + fs:
                return struct.unpack_from("<I", data, off + a - va)[0]
        return None
    return word


def is_start(word, v, allow_j=False):
    """The first instruction after a return (a `jr`, its delay slot, padding nops) at an 8-byte boundary."""
    if v & 7:
        return False
    q = v - 4
    for _ in range(12):
        w = word(q)
        if w is None:
            return False
        if w != 0:
            break
        q -= 4
    else:
        return False

    def jr(w):
        return w is not None and ((w >> 26 == 0 and w & 0x3F == 8) or (allow_j and w >> 26 == 2))
    # the last real word is the `jr` (its delay slot was a nop) or the delay slot of the `jr` before it
    return jr(word(q)) or jr(word(q - 4))


def known_starts():
    """Function starts of the decomp's census (tools/p3/data/function_state.tsv)."""
    out = set()
    for line in (ROOT / "tools" / "p3" / "data" / "function_state.tsv").read_text().splitlines():
        if line.startswith(("#", "addr")) or not line:
            continue
        out.add(int(line.split("	")[0], 16))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", default="")
    a = ap.parse_args()
    elf = next((c for c in [a.elf] + CANDIDATES if c and Path(c).is_file()), None)
    if elf is None:
        sys.exit("fnptr_starts: no SLUS_216.21 (pass --elf or set P3_ELF)")
    word = load(elf)
    known = known_starts()
    rows = []   # (word address, value) in address order
    for line in (ROOT / "config" / "retail_fnptr_words.txt").read_text().splitlines():
        f = line.split()
        if not f or f[0] in ("sha256", "image") or line.startswith("#"):
            continue
        v = f[2] if len(f) >= 3 and f[1] == "s" else f[1] if len(f) == 2 and f[1] != "s" else None
        if v:
            rows.append((int(f[0], 16), int(v, 16)))
    # A run of pointer words (NULL slots allowed) with a known function start in it, or with three entries that all look like function starts, is a vtable or
    # callback table: its entries that look like function starts are function starts too. A jump table (case labels inside one function) has no known start and is left alone.
    starts = set()
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1][0] - rows[j][0] <= 8 and not any(word(x) is None for x in (rows[j][0],)):
            j += 1
        run = rows[i:j + 1]
        strict = [v for _, v in run if v in known or is_start(word, v)]
        loose = {v for _, v in run if v in known or is_start(word, v, True)}
        if any(v in known for _, v in run) or (strict and len(loose) >= 3):
            starts.update(v for _, v in run if v not in known and is_start(word, v, True))   # a thunk ends in `j`
        elif len(run) == 1 and run[0][1] not in known and is_start(word, run[0][1], True):
            # An isolated pointer (a function-pointer field of a struct or vtable whose neighbours are filled at run time: `0x007A1DE8 -> 0x0055A8E8`, the CRI device control
            # hook) whose target looks like a function start is one too: a call through it ran MIPS bytes as x86 (SIGILL at the guest address). A run of several words that has
            # no known start is a jump table (case labels) and is left alone.
            starts.add(run[0][1])
        i = j + 1
    starts = sorted(starts)
    values = {v for _, v in rows}
    out = ["# Code addresses that retail vtables and callback tables (pointer runs holding a known function) point at and that look like function starts (tools/p3/fnptr_starts.py, from the retail executable; addresses only)."]
    out += ["%08x" % v for v in starts]
    (ROOT / "config" / "retail_fnptr_starts.txt").write_text("\n".join(out) + "\n", newline="\n") if False else open(ROOT / "config" / "retail_fnptr_starts.txt", "w", newline="\n").write("\n".join(out) + "\n")
    print(f"fnptr_starts: {len(starts)} of {len(values)} pointed-to code addresses", file=sys.stderr)


if __name__ == "__main__":
    main()
