#!/usr/bin/env python3
"""Evidence for the rows of config/p3_literals.tsv, read off the retail executables (inputs at run time; nothing of them is stored).

    python tools/p3/audit_literals.py verify  --p3-elf SLUS_216.21 [--p4-elf SLUS_217.82]
    python tools/p3/audit_literals.py propose --p3-elf SLUS_216.21 [--p4-elf SLUS_217.82]

verify    re-checks every `p3` row against the executables:
            own:<fn> / asm:<fn>   the Persona 3 function at <fn> forms the address (lui/addiu/ori pairs, loads and stores off a lui, gp-relative
                                  accesses, a base kept through `addu`)
            fn:<addr>             the address is a function start of the census (tools/p3/data/function_state.tsv)
            string:<p4>/content:<p4>   (needs the Persona 4 executable) the NUL-terminated string / the first words at <p4> in Persona 4 equal those at the row's
                                  address in Persona 3, a function word counting as equal when the identical-twin map pairs the two
            twin:<p4>             the identical-twin pair that carries the Persona 4 address is unique (the Persona 3 function is claimed by one P4 function,
                                  exact opcodes, 32+ bytes) and its aligned address forms give <p4> -> the row's address
          rows with other evidence (symbol:, gp:, manual:) are listed, not checked.
propose   lists the literals that check_literals.py does not know, with the first evidence that holds (own: for a function named func_XXXXXXXX or an
          override named after its Persona 3 address, else fn:, else the Persona 3 functions that form the value), so that a reviewer can add the row.

The executables are not in the repository; the analysis tables (twinmap.tsv, function_state.tsv) are addresses only.
"""
import argparse
import bisect
import collections
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_literals as cl  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "tools" / "p3" / "data"
P3_GP, P4_GP = 0x007D2CF0, 0x007690F0
LOADS = {0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2E, 0x2F, 0x1E, 0x1F, 0x31, 0x35, 0x37, 0x39, 0x3D, 0x3F, 0x32, 0x3A}


class Elf:
    def __init__(self, path, gp):
        self.b = Path(path).read_bytes()
        self.gp = gp
        phoff = struct.unpack_from("<I", self.b, 0x1C)[0]
        size, count = struct.unpack_from("<HH", self.b, 0x2A)
        self.segs = []
        for i in range(count):
            t, off, va, _pa, fs, ms, _fl, _al = struct.unpack_from("<IIIIIIII", self.b, phoff + i * size)
            if t == 1:
                self.segs.append((va, off, fs, ms))

    def w(self, a):
        for va, off, fs, ms in self.segs:
            if va <= a < va + fs:
                return struct.unpack_from("<I", self.b, off + a - va)[0]
            if va + fs <= a < va + ms:
                return 0
        return None

    def bytes(self, a, n):
        for va, off, fs, _ms in self.segs:
            if va <= a < va + fs:
                return self.b[off + a - va:off + a - va + n]
        return None


def sx(v):
    return v - 0x10000 if v & 0x8000 else v


def formed(elf, start, end):
    """[(index, pc, value, kind)]: the addresses the code in [start, end) forms"""
    out, regs = [], {}
    for k, pc in enumerate(range(start, end, 4)):
        w = elf.w(pc)
        if w is None:
            break
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 0x0F:
            regs[rt] = (imm << 16) & 0xFFFFFFFF
        elif op in (0x09, 0x0D) and rs in regs:
            v = (regs[rs] + (imm if op == 0x0D else sx(imm))) & 0xFFFFFFFF
            out.append((k, pc, v, "pair"))
            regs[rt] = v
        elif op in LOADS:
            if rs in regs:
                out.append((k, pc, (regs[rs] + sx(imm)) & 0xFFFFFFFF, "lui-ls"))
            elif rs == 28:
                out.append((k, pc, (elf.gp + sx(imm)) & 0xFFFFFFFF, "gp"))
            if op in (0x1A, 0x1B, 0x1E, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x37):     # an integer load writes GPR rt (lwc1/lwc2/ldc1 write an FPU or VU register: rt is not a GPR there; Izanagi 8badbd6b08)
                regs.pop(rt, None)
        elif op in (0x09, 0x0D, 0x0C, 0x08, 0x0A, 0x0B, 0x0E):
            if rs == 28 and op == 0x09:
                out.append((k, pc, (elf.gp + sx(imm)) & 0xFFFFFFFF, "gp-addr"))
            regs.pop(rt, None)
        elif op == 0:
            rd, fn = (w >> 11) & 31, w & 63
            if fn in (0x21, 0x2D, 0x25, 0x20, 0x2C) and (rs in regs) != (rt in regs):
                regs[rd] = regs[rs if rs in regs else rt]
            else:
                regs.pop(rd, None)
    return out


def tsv(path):
    return [l.split("\t") for l in Path(path).read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]


class Tables:
    def __init__(self, p3, p4):
        self.p3, self.p4 = p3, p4
        self.sizes = {int(f[0], 16): int(f[4]) for f in tsv(DATA / "function_state.tsv")[1:]}
        self.starts = sorted(self.sizes)
        self.twin = [f for f in tsv(DATA / "twinmap.tsv")[1:] if len(f) >= 10]
        self._formed = {}

    def forms(self, fn, value):
        if fn not in self._formed:
            n = self.sizes.get(fn, 128)
            self._formed[fn] = {v for _k, _pc, v, _kd in formed(self.p3, fn, fn + n)}
            # a function the census sizes short: read on to the next function start
            i = bisect.bisect_right(self.starts, fn)
            if i < len(self.starts):
                self._formed[fn] |= {v for _k, _pc, v, _kd in formed(self.p3, fn, min(self.starts[i], fn + 0x2000))}
        return value in self._formed[fn]

    def is_start(self, value):
        return value in self.sizes

    def unique_pairs(self):
        """{p4 start: (p3 start, size)} of the exact, unique-claim twins of 32+ bytes"""
        claims = collections.Counter(f[5] for f in self.twin if f[5])
        out = {}
        for f in self.twin:
            if f[5] and f[8] == "norm-exact" and f[9] == "high" and int(f[1]) >= 32 and claims[f[5]] == 1 and f[1] == f[6]:
                out[int(f[0], 16)] = (int(f[5], 16), int(f[1]))
        return out

    def twin_votes(self):
        votes = collections.defaultdict(collections.Counter)
        for a4, (a3, n) in self.unique_pairs().items():
            b = {k: (v, kd) for k, _pc, v, kd in formed(self.p3, a3, a3 + n)}
            for k, _pc, v4, kd in formed(self.p4, a4, a4 + n):
                if k in b and b[k][1] == kd:
                    votes[v4][b[k][0]] += 1
        return votes


def cstr(elf, a):
    b = elf.bytes(a, 96)
    if not b:
        return None
    i = b.find(b"\0")
    return b[:i] if i > 0 else None


def hexval(s):
    return int(re.match(r"[0-9a-fA-F]+", s).group(0), 16)


def verify(t, rows):
    bad = unchecked = ok = 0
    votes = None
    for (name, value), (cls, ev) in sorted(rows.items()):
        if cls != "p3":
            continue
        kind = ev.split(":", 1)[0]
        good = None
        if kind in ("own", "asm"):
            good = t.forms(hexval(ev.split(":", 1)[1]), value)
        elif kind == "fn":
            good = t.is_start(value)
        elif kind in ("string", "content") and t.p4:
            p4 = hexval(ev.split(":", 1)[1])
            if kind == "string":
                a, b = cstr(t.p4, p4), cstr(t.p3, value)
                good = a is not None and a == b
            else:
                w4 = [t.p4.w(p4 + 4 * i) for i in range(16)]
                w3 = [t.p3.w(value + 4 * i) for i in range(16)]
                good = sum(1 for x, y in zip(w4, w3) if x == y) >= 8
        elif kind == "twin" and t.p4:
            votes = votes or t.twin_votes()
            good = votes.get(hexval(ev.split(":", 1)[1]), {}).get(value, 0) > 0
        else:
            unchecked += 1
            continue
        if good:
            ok += 1
        else:
            bad += 1
            print("verify: %s %08x (%s) does not hold" % (name, value, ev))
    print("verify: %d rows hold, %d do not, %d not checked here (symbol:/gp:/manual:, or no Persona 4 executable)" % (ok, bad, unchecked))
    return 1 if bad else 0


def propose(t, rows):
    from fnmatch import fnmatch  # noqa: F401
    known = set(rows)
    n = 0
    for top in cl.ROOTS:
        for path in sorted((ROOT / top).rglob("*")):
            if path.suffix not in cl.EXTS or not path.is_file():
                continue
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            if cl.GENERATED in text[:600]:
                continue
            owner = int(path.name[:8], 16) if top == "overrides" and re.match(r"[0-9a-f]{8}", path.name) else None
            for ln, token, value, wrapper in cl.scan(text):
                if wrapper or (rel, value) in known:
                    continue
                known.add((rel, value))
                fn = owner
                if fn is None:
                    names = re.findall(r"\b(?:func|FUN)_([0-9a-fA-F]{8})\b", text.split("\n")[ln - 1])
                    fn = int(names[0], 16) if names else None
                if fn and t.forms(fn, value):
                    row = "p3\town:%08x" % fn
                elif t.is_start(value):
                    row = "p3\tfn:%08x" % value
                else:
                    others = [a for a in t.starts if t.forms(a, value)][:3]
                    row = "?\tformed by %s (a Persona 4 address if no Persona 3 function forms it: wrap it in P3_NO_COUNTERPART)" % (
                        ", ".join("%08x" % a for a in others) or "no Persona 3 function")
                print("%s\t%08x\t%s\t# %s:%d %s" % (rel, value, row, rel, ln, token))
                n += 1
    print("propose: %d literals without a row" % n, file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("verify", "propose"))
    ap.add_argument("--p3-elf", required=True)
    ap.add_argument("--p4-elf")
    a = ap.parse_args()
    t = Tables(Elf(a.p3_elf, P3_GP), Elf(a.p4_elf, P4_GP) if a.p4_elf else None)
    rows, problems = cl.load_ledger(ROOT)
    if problems:
        print("\n".join(problems), file=sys.stderr)
    return verify(t, rows) if a.command == "verify" else propose(t, rows)


if __name__ == "__main__":
    sys.exit(main())
