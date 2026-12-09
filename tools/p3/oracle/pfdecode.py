#!/usr/bin/env python3
"""pfdecode.py TRACE.jsonl STATE.p2s [--out FILE] : decode a p4hook --call-trace of the game's printf (0x005225a8) with --call-mem a1:48 into the text lines the port prints.

Each output line is `f<frame> ra=<caller> <repr of the text>` (what ttycmp.py reads). The format string is read out of STATE (the savestate the run started from or any later one:
format strings are static data); `%s` takes the string at a1 from the trace's memory words, else (another argument) the string at that address when it points into the static
image (below 0x00a00000: names the game prints from tables), `%d %x %u` take the argument registers in order. A string argument that cannot be read stays `%s`.
"""
import re, struct, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2s

STATIC_END = 0x00a00000   # the loaded image and its data end before the RW/engine heaps


def printable(b):
    return len(b) > 0 and all(32 <= c < 127 or c in (9, 10) for c in b)


def decode(trace, ram):
    out, cur = [], None
    for line in open(trace):
        m = re.match(r"f(\d+) #(\d+) draws=\d+ ra=([0-9a-f]+) in ([0-9a-f ]+)$", line.strip())
        if m:
            cur = {"f": int(m.group(1)), "ra": int(m.group(3), 16), "args": [int(x, 16) for x in m.group(4).split()], "mem": b""}
            continue
        m = re.match(r"\s*mem ([0-9a-f]+): ([0-9a-f ]+)$", line)
        if m and cur is not None:
            cur["mem"] = b"".join(struct.pack("<I", int(x, 16)) for x in m.group(2).split())
            fmt_a = cur["args"][0]
            fmt = ram.cstr(fmt_a, 200) if 0x100000 <= fmt_a < 0x2000000 else "?"
            a1raw = cur["mem"].split(b"\0")[0]
            a1s = a1raw.decode("latin1") if printable(a1raw) else None
            args = iter(range(1, len(cur["args"])))

            def conv(mm):
                try:
                    i = next(args)
                except StopIteration:
                    return mm.group(0)
                v = cur["args"][i]
                c = mm.group(2)
                if c == "s":
                    if i == 1 and a1s is not None:
                        return a1s
                    if 0x100000 <= v < STATIC_END:
                        s = ram.bytes(v, 64).split(b"\0")[0]
                        if printable(s):
                            return s.decode("latin1")
                    return "%s"
                if c == "c":
                    return chr(v & 0xff)
                if c in "di":
                    return str(v - (1 << 32) if v & 0x80000000 else v)
                if c in "u":
                    return str(v)
                if c in "xX":
                    return ("%" + mm.group(1) + c) % v
                return mm.group(0)
            txt = re.sub(r"%(0?\d*)([sdiuxXc])", conv, fmt)
            out.append(f"f{cur['f']:5d} ra={cur['ra']:08x} {txt.strip()!r}")
            cur = None
    return out


def main():
    a = sys.argv[1:]
    dest = None
    if "--out" in a:
        i = a.index("--out")
        dest = a[i + 1]
        del a[i:i + 2]
    if len(a) != 2:
        print(__doc__)
        return 2
    lines = decode(a[0], p2s.Ram.load(a[1]))
    if dest:
        with open(dest, "w", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
