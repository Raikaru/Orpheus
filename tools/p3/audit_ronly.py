#!/usr/bin/env python3
"""Host data objects that the game's C reads and nothing ever writes (class 28 of docs/p3/bug-classes.md: `gFclShopSlots`, found by an earlier batch, 2026-12-07).

The mirror compiles the decomp as host code. A variable the decomp defines (`FclShopSlot *gFclShopSlots;`) and that no symbol list places at its retail word gets
**host storage, zero**, while retail's `.sdata` holds a pointer to a static table there (`0x007cd8f0` = `0x006ad4c0`) and nothing in the game ever writes it: every
reader sees NULL (or 0) in the port and the table in retail. The sweep's other audits find the doubled objects (one word, two names: classes 14-16) and the statics that no
C function writes (`audit_statics.py` NEVER); this one reads the **linked binary**, so it sees every definition whatever its spelling (a global, a `static`, a name the symbol
lists spell as a different type, a placement row the mirror pass skipped):

  1. `nm -S` of the linked p3pc: every host data symbol (`B b D d`);
  2. `objdump -d`: for each function, the instructions whose operand is an address inside one of them, as a read (`mov sym,%reg`, `cmp`, `push`...), a write (the destination
     operand of `mov`, `add`, `inc`, a store of the FPU) or an address taken (`$sym`, `lea`);
  3. a symbol with readers, no writer and no address taken is **never set by any C function**: either the variable really is set by code the port does not compile from C (a
     table, a callback registered by a library setter, an override: a placement row or an initialiser is missing), or retail's image holds its value in the ELF (the case that
     crashed), or it is a constant. Each such symbol is accepted by a row of `config/ronly_ledger.tsv` (name, reason, what was checked) or reported.

    python tools/p3/audit_ronly.py --binary <p3pc of a Linux i386 build> [--ledger config/ronly_ledger.tsv] [--list] [--rows]

Exit status 1 when a symbol is neither in the ledger nor placed. A binary that is not i386 ELF (the Windows builds use other operand forms) is not read: the names are the
same on every target. No data of the retail executable is read here (the check that retail's word holds a value is by hand, `tools/p3/audit_statics_xunit.py` has the machinery).
"""
import argparse
import bisect
import collections
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ADDR = re.compile(r"(\$)?0x([0-9a-f]{6,8})\b")
READ_ONLY_MN = ("cmp", "test", "ucomi", "comis", "fld", "fcom", "fild", "push")
WRITE_MN = ("mov", "add", "sub", "or", "and", "xor", "adc", "sbb", "sh", "sa", "ro", "imul")


def data_symbols(binary):
    out = subprocess.run(["nm", "-S", "-n", binary], capture_output=True, text=True, check=True).stdout
    syms = []
    for line in out.splitlines():
        p = line.split()
        if len(p) == 4 and p[2] in "BbDd":
            syms.append((int(p[0], 16), int(p[1], 16), p[2], p[3]))
    syms.sort()
    return syms


def operands(ops):
    depth, cur, out = 0, "", []
    for ch in ops:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def placement_rows(binary, syms):
    """`name 0xADDR data` rows of config/port_symbols*.txt whose name is nevertheless a host data symbol of the binary: the mirror passes (tools/p3_placed.py, p3_mirror.py
    externalize_named_data) did not make the definition extern, so the C has its own object and the retail word is another one."""
    out = subprocess.run(["nm", "-S", "-n", binary], capture_output=True, text=True, check=True).stdout
    absolute = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 3 and p[-2] == "A":
            absolute.setdefault(p[-1], set()).add(int(p[0], 16))
    host = {s[3] for s in syms}
    bad = []
    for name in ("port_symbols.txt", "port_symbols_manual.txt", "port_symbols_statics.txt"):
        f = ROOT / "config" / name
        if not f.is_file():
            continue
        for line in f.read_text().splitlines():
            m = re.match(r"(\w+)\s+0x([0-9A-Fa-f]+)\s+data\b", line)
            if m and m.group(1) in host and int(m.group(2), 16) not in absolute.get(m.group(1), ()):
                bad.append((m.group(1), int(m.group(2), 16), name))
    return bad


def references(binary, syms):
    """name -> {'R': {functions}, 'W': {...}, 'P': {...}}"""
    starts = [s[0] for s in syms]
    lo, hi = starts[0], max(s[0] + s[1] for s in syms)
    refs = collections.defaultdict(lambda: {"R": set(), "W": set(), "P": set()})
    dis = subprocess.Popen(["objdump", "-d", "--no-show-raw-insn", binary], stdout=subprocess.PIPE, text=True)
    cur = None
    for line in dis.stdout:
        if line.endswith(">:\n") and line[0].isdigit():
            cur = line.split("<")[1].rsplit(">", 1)[0]
            continue
        if cur is None or "\t" not in line:
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 2:
            continue
        mn, _, ops = parts[1].strip().partition(" ")
        ops = ops.strip()
        for m in ADDR.finditer(ops):
            v = int(m.group(2), 16)
            if not lo <= v < hi:
                continue
            k = bisect.bisect_right(starts, v) - 1
            if k < 0:
                continue
            a, size, _, name = syms[k]
            if not a <= v < a + max(size, 1):
                continue
            ops_l = operands(ops)
            hit = [i for i, o in enumerate(ops_l) if m.group(0) in o]
            last = bool(hit) and hit[0] == len(ops_l) - 1
            if m.group(1) or mn.startswith("lea"):
                kind = "P"
            elif mn.startswith(READ_ONLY_MN):
                kind = "R"
            elif mn.startswith(("fst", "fist")):
                kind = "W"
            elif last and len(ops_l) > 1 and mn.startswith(WRITE_MN) and not mn.startswith(("movs", "movz")):
                kind = "W"
            elif last and len(ops_l) == 1 and mn.startswith(("inc", "dec", "neg", "not", "set")):
                kind = "W"
            else:
                kind = "R"
            refs[name][kind].add(cur)
    dis.wait()
    return refs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True)
    ap.add_argument("--ledger", default=str(ROOT / "config" / "ronly_ledger.tsv"))
    ap.add_argument("--list", action="store_true", help="print every read-only symbol, ledger or not")
    ap.add_argument("--rows", action="store_true", help="also check that every `data` row of config/port_symbols*.txt took effect: a name the rows place at a retail word but the binary still defines as host storage")
    a = ap.parse_args()
    syms = data_symbols(a.binary)
    bad_rows = placement_rows(a.binary, syms) if a.rows else []
    refs = references(a.binary, syms)
    ledger = {}
    p = Path(a.ledger)
    if p.is_file():
        for line in p.read_text().splitlines():
            f = line.split("\t")
            if line and not line.startswith("#") and len(f) >= 2:
                ledger[f[0]] = f[1:]
    found = {}
    for addr, size, kind, name in syms:
        r = refs.get(name)
        if r and r["R"] and not r["W"] and not r["P"]:
            found[name] = (hex(addr), size, kind, sorted(r["R"])[:3], len(r["R"]))
    new = [n for n in found if n not in ledger]
    stale = [n for n in ledger if n not in found]
    for n, v in sorted(found.items(), key=lambda kv: kv[1][0]):
        if a.list or n in new:
            print("%s %s %s size=%d readers=%d (%s)%s" % ("NEW " if n in new else "ok  ", n, v[0], v[1], v[4], ", ".join(v[3]), "" if n in new else "  # " + ledger[n][0]))
    for n in stale:
        print("stale ledger row (no longer read-only, or gone): %s" % n)
    for name, addr, where in bad_rows:
        print("ROW NOT APPLIED %s 0x%08x (%s): the binary still defines it as host storage at %s" % (name, addr, where, hex(next(s[0] for s in syms if s[3] == name))))
    print("audit_ronly: %d host data symbols, %d read and never written, %d in the ledger, %d new%s" % (len(syms), len(found), len(found) - len(new), len(new), ", %d placement rows not applied" % len(bad_rows) if a.rows else ""))
    return 1 if new or bad_rows else 0


if __name__ == "__main__":
    sys.exit(main())
