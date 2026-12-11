#!/usr/bin/env python3
"""printf-family calls of the decomp whose format is NOT a string literal (the half of class 13 that audit_varargs.py lists only as NOFMT).

`sprintf(text, sSflPselNumberFormat)` with `sSflPselNumberFormat` = "%d" (sfl_psel.c sflPselSetDigitFrames) compiles on MIPS to a call that leaves the caller's a2 (the value) in place, and on i386 the
formatter reads a stack word that nothing wrote (the Persona-select list's page-count digits wrote past their sprites and the next draw faulted: docs/p3/bug-classes.md,
class 27). audit_varargs.py takes the format from a literal at the call; this resolves a NAME instead: a `const char NAME[] = "..."` of the decomp, or the string the retail
executable holds at the address a `D_xxxxxxxx` / `DAT_xxxxxxxx` name carries, and compares its conversions with the arguments the call passes:

  COUNT       fewer arguments than conversions (the callee reads stack words nobody wrote)
  EXTRA       more arguments than conversions (harmless on i386 cdecl, listed)
  UNRESOLVED  the format is a pointer / expression whose text this cannot find (listed with --all)

No clang and no build needed (a regex over the decomp's own source); the retail executable is a runtime input (`--elf`, `$P3_ELF`, or the paths of retail_sigs.py).
Printf-like callees: `printf`, `sprintf`, `snprintf`, `fprintf` and every function the headers declare with `...` whose last named parameter is `fmt` / `format`.

    python tools/p3/audit_nofmt.py [--decomp decomp] [--elf SLUS_216.21] [--all] [--literals]
"""
import argparse
import os
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import retail_sigs as RS  # noqa: E402

_ap = argparse.ArgumentParser()
_ap.add_argument("--decomp", default="decomp")
_ap.add_argument("--elf", default="")
_ap.add_argument("--all", action="store_true")
_ap.add_argument("--tsv", default="", help="write config/printf_formats.tsv: `name<TAB>conversions` of every resolved format NAME (numbers only; tools/p3/check_abi.py reads it)")
_ap.add_argument("--literals", action="store_true", help="also compare the literal formats (audit_varargs.py's COUNT, from the source text: a second opinion without a build)")
_a = _ap.parse_args()
ROOT = Path(_a.decomp)
ELF = next((c for c in [_a.elf, os.environ.get("P3_ELF", "")] + RS.DEFAULT_ELF if c and Path(c).is_file()), None)
if ELF is None:
    sys.exit("audit_nofmt: no SLUS_216.21 (pass --elf or set P3_ELF)")

data = open(ELF, "rb").read()
phoff, = struct.unpack_from("<I", data, 0x1c)
phentsize, phnum = struct.unpack_from("<HH", data, 0x2a)
segs = []
for i in range(phnum):
    t, off, va, pa, fsz, msz, fl, al = struct.unpack_from("<8I", data, phoff + i * phentsize)
    if t == 1:
        segs.append((va, off, fsz))


def cstr(addr):
    for va, off, fsz in segs:
        if va <= addr < va + fsz:
            o = off + addr - va
            e = data.index(b"\0", o)
            return data[o:e].decode("latin1")
    return None


SPEC = re.compile(r"%(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?(?:\.(?P<prec>\*|\d+))?(?P<len>hh|h|ll|l|L|z|j|t)?(?P<conv>[diouxXcsSpfFeEgGaAn%])")


def nconv(fmt):
    n = 0
    for m in SPEC.finditer(fmt):
        if m["conv"] == "%":
            continue
        n += 1 + (m["width"] == "*") + (m["prec"] == "*")
    return n


srcs = list(ROOT.glob("src/**/*.c")) + list(ROOT.glob("include/**/*.h"))
text_of = {p: p.read_text(errors="replace") for p in srcs}

# variadic functions: name -> index of the format argument
var = {"sprintf": 1, "printf": 0, "fprintf": 1, "snprintf": 2}
for p, t in text_of.items():
    for m in re.finditer(r"\b(\w+)\s*\(([^;{}()]*)\.\.\.\s*\)", t):
        fixed = [x for x in m.group(2).split(",") if x.strip()]
        if fixed and re.search(r"\b(fmt|format)\s*$", fixed[-1]) and m.group(1) not in ("if", "while", "for", "switch"):
            var.setdefault(m.group(1), len(fixed) - 1)

# retail addresses of the decomp's named data (config/symbol_addrs.txt, symbols_recovered.txt: `name = 0xADDR; // type:...`), and the gp-relative spellings (`gp0xffffaa08`)
addr_of = {}
for cf in ("config/symbol_addrs.txt", "config/symbols_recovered.txt"):
    cp = ROOT / cf
    if cp.is_file():
        for l in cp.read_text(errors="replace").splitlines():
            m = re.match(r"\s*(\w+)\s*=\s*0x([0-9a-fA-F]+)\s*;", l)
            if m:
                addr_of.setdefault(m.group(1), int(m.group(2), 16))
GP = addr_of.get("_gp")

# string definitions
strs = {}
ambiguous = set()
for p, t in text_of.items():
    for m in re.finditer(r'\b(\w+)\s*\[[^\]]*\]\s*=\s*((?:"(?:[^"\\]|\\.)*"\s*)+);', t):
        lit = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2)))
        val = lit.encode().decode("unicode_escape", "replace")
        if strs.setdefault(m.group(1), val) != val:
            ambiguous.add(m.group(1))   # two statics of one name with other strings: no resolution by name alone


def split_args(t, i):
    depth, cur, out, instr, j = 0, [], [], None, i
    while j < len(t):
        c = t[j]
        if instr:
            cur.append(c)
            if c == "\\":
                j += 1
                cur.append(t[j])
            elif c == instr:
                instr = None
        elif c in "\"'":
            instr = c
            cur.append(c)
        elif c in "([{":
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                out.append("".join(cur).strip())
                return out, j
            cur.append(c)
        elif c == "," and depth == 1:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        j += 1
    return None, j


rows = []
resolved = {}
pat = re.compile(r"\b(" + "|".join(sorted(map(re.escape, var), key=len, reverse=True)) + r")\s*\(")
for p, t in text_of.items():
    if p.suffix != ".c":
        continue
    for m in pat.finditer(t):
        name = m.group(1)
        # skip declarations / definitions: preceded by a type word on the same line
        ls = t.rfind("\n", 0, m.start()) + 1
        pre = t[ls:m.start()]
        if re.search(r"\b(void|int|s32|u32|char|float|f32)\s*\**\s*$", pre):
            continue
        args, _ = split_args(t, m.end() - 1)
        if args is None:
            continue
        fi = var[name]
        if len(args) <= fi:
            continue
        f = args[fi]
        line = t.count("\n", 0, m.start()) + 1
        if f.startswith('"') or re.match(r"^\(\w[\w ]*\*?\)\s*\"", f):
            if _a.literals:
                lit = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', f))
                have = len(args) - fi - 1
                want = nconv(lit)
                if have != want:
                    rows.append(("COUNT" if have < want else "EXTRA", p, line, name, f[:40], have, "%d conv  %r (literal)" % (want, lit[:50])))
            continue
        f = re.sub(r"^\(\s*(?:const\s+)?(?:char|u8|s8|void)\s*\*\s*\)\s*", "", f)
        ident = re.fullmatch(r"&?\s*([A-Za-z_]\w*)(?:\s*\[\s*0\s*\])?", f)
        fmt = None
        src = ""
        if ident:
            nm = ident.group(1)
            if nm in ambiguous:
                pass
            elif nm in strs:
                fmt, src = strs[nm], "decomp"
            else:
                h = re.fullmatch(r"(?:D|DAT|d)_?([0-9a-fA-F]{8})(?:_\w+)?", nm)
                g = re.fullmatch(r"gp(0x[0-9a-fA-F]+)", nm)
                if h:
                    fmt, src = cstr(int(h.group(1), 16)), "elf"
                elif nm in addr_of:
                    fmt, src = cstr(addr_of[nm]), "elf (%s)" % nm
                elif g and GP is not None:
                    fmt, src = cstr((GP + int(g.group(1), 16)) & 0xffffffff), "elf (gp)"
                    if fmt is None:
                        fmt, src = cstr((GP + int(g.group(1), 16) - (1 << 32)) & 0xffffffff), "elf (gp)"
        have = len(args) - fi - 1
        if fmt is not None and ident:
            resolved[ident.group(1)] = nconv(fmt)
        if fmt is None:
            rows.append(("UNRESOLVED", p, line, name, f[:40], have, ""))
            continue
        want = nconv(fmt)
        kind = "OK" if have >= want else "COUNT"
        if have > want:
            kind = "EXTRA"
        rows.append((kind, p, line, name, f[:40], have, "%d conv  %r (%s)" % (want, fmt[:50], src)))

for r in sorted(rows, key=lambda r: (r[0], str(r[1]), r[2])):
    if r[0] in ("OK", "UNRESOLVED") and not _a.all:
        continue
    print("%-10s %s:%d %s(%s) args=%d %s" % (r[0], str(r[1]).replace("\\", "/"), r[2], r[3], r[4], r[5], r[6]))
if _a.tsv:
    with open(_a.tsv, "w", newline="\n") as o:
        o.write("# Written by tools/p3/audit_nofmt.py --tsv (docs/p3/bug-classes.md class 27): the number of conversions of each printf-family format that a call names instead of spelling\n")
        o.write("# as a literal (`sprintf(text, sSflPselNumberFormat)`), from the decomp's own strings and the retail executable. Numbers only. tools/p3/check_abi.py (varargs-count) compares them with the calls.\n")
        for nm in sorted(resolved):
            o.write("%s\t%d\n" % (nm, resolved[nm]))
c = {}
for r in rows:
    c[r[0]] = c.get(r[0], 0) + 1
print(c)
