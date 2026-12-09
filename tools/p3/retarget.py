#!/usr/bin/env python3
"""Retarget Persona 4 retail-address names to their Persona 3 twins (the identical-twin map of spike B).

Izanagi's port code names retail functions and data by P4 address (`func_0043ece8`, `D_00887220`, `iGpffff84a0`). A name whose function has a
byte-identical P3 twin (address-normalised; tools/p3/data/addrmap.tsv, addresses only) is the same function at another address: the token is
rewritten to the P3 address. Data names map through the twin functions' own references (`twin-ref` rows).

Everything else is never guessed. An unmapped token is renamed `p4only_<token>`: it can no longer alias whatever lives at that address in
P3 (a P4 function address is usually a different P3 function), and a reference to it is an undefined symbol the link reports.

    python tools/p3/retarget.py [--report] FILE_OR_DIR...

Literals (`0x00123456`) are not touched: a constant is not necessarily an address. docs/p3/M1-REPORT.md lists the files that carry them.
"""
import argparse
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
P3_GP = 0x007D2CF0
P4_GP = 0x007690F0
FUNC_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(func|FUN)_([0-9a-fA-F]{8})(?![A-Za-z0-9_])")
DATA_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(D|DAT|jtbl|PTR_DAT)_([0-9a-fA-F]{8})(?![A-Za-z0-9_])")
GP_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(iGp|fGp|gp0x)([0-9a-f]{8})(?![A-Za-z0-9_])")
SIMD_TOKEN = re.compile(r"(?<=__DECL_SIMD_)(func)_([0-9a-fA-F]{8})")
CODE_OK = {"norm-exact", "norm-exact-ambig-resolved", "norm-prefix"}
DATA_OK = {"twin-ref"}


def collapsed_targets():
    """P3 functions that more than one P4 function maps to (identical stubs, lock/unlock pairs): the map is not injective there, so a
    P4-address token cannot be trusted to mean that P3 function. Only a source whose name equals the P3 name survives."""
    by_target = {}
    for line in (DATA / "twinmap.tsv").read_text().splitlines()[1:]:
        f = line.split("	")
        if len(f) >= 10 and f[8] in CODE_OK and f[5]:
            by_target.setdefault(int(f[5], 16), []).append((int(f[0], 16), f[3], f[7]))
    keep = {}
    for tgt, rows in by_target.items():
        if len(rows) == 1:
            continue
        named = [r for r in rows if r[1] and r[1] == r[2]]
        keep[tgt] = {named[0][0]} if len(named) == 1 else set()
    return keep


def load_map():
    code, data = {}, {}
    collapsed = collapsed_targets()
    for line in (DATA / "addrmap.tsv").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        a4, kind, a3, method, conf = (line.split("\t") + [""] * 5)[:5]
        if not a3:
            continue
        if kind == "code" and method in CODE_OK:
            if int(a3, 16) in collapsed and int(a4, 16) not in collapsed[int(a3, 16)]:
                continue
            code[int(a4, 16)] = int(a3, 16)
        elif kind == "data" and method.split("(")[0] in DATA_OK:
            data[int(a4, 16)] = int(a3, 16)
    # the whole twin map covers functions the port code does not mention yet
    for line in (DATA / "twinmap.tsv").read_text().splitlines()[1:]:
        f = line.split("\t")
        if len(f) >= 10 and f[8] in CODE_OK and f[5]:
            if int(f[5], 16) in collapsed and int(f[0], 16) not in collapsed[int(f[5], 16)]:
                continue
            code.setdefault(int(f[0], 16), int(f[5], 16))
    return code, data


def retarget_text(text, code, data, stats):
    def fn(m):
        a4 = int(m.group(2), 16)
        a3 = code.get(a4)
        if a3 is None:
            stats["code_unmapped"].add(m.group(0))
            return "p4only_" + m.group(0)
        stats["code_mapped"].add(m.group(0))
        return "%s_%08x" % (m.group(1), a3) if m.group(1) == "func" else "FUN_%08X" % a3

    def dat(m):
        a4 = int(m.group(2), 16)
        a3 = data.get(a4)
        if a3 is None:
            stats["data_unmapped"].add(m.group(0))
            return "p4only_" + m.group(0)
        stats["data_mapped"].add(m.group(0))
        return "%s_%08X" % (m.group(1), a3)

    def gp(m):
        v = int(m.group(2), 16)
        disp = v - (1 << 32) if v & 0x80000000 else v
        a4 = (P4_GP + disp) & 0xFFFFFFFF
        a3 = data.get(a4)
        if a3 is None:
            stats["gp_unmapped"].add(m.group(0))
            return "p4only_" + m.group(0)
        d3 = a3 - P3_GP
        if not -0x8000 <= d3 <= 0x7FFF:
            stats["gp_unmapped"].add(m.group(0))
            return "p4only_" + m.group(0)
        stats["gp_mapped"].add(m.group(0))
        return "%s%08x" % (m.group(1), d3 & 0xFFFFFFFF)

    text = SIMD_TOKEN.sub(lambda m: "func_%08x" % code[int(m.group(2), 16)] if int(m.group(2), 16) in code else m.group(0), text)
    text = FUNC_TOKEN.sub(fn, text)
    text = DATA_TOKEN.sub(dat, text)
    return GP_TOKEN.sub(gp, text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args()
    code, data = load_map()
    stats = {k: set() for k in ("code_mapped", "code_unmapped", "data_mapped", "data_unmapped", "gp_mapped", "gp_unmapped")}
    files = []
    for p in map(Path, a.paths):
        files += sorted(q for q in p.rglob("*") if q.suffix in (".c", ".h", ".S", ".inc")) if p.is_dir() else [p]
    changed = 0
    for p in files:
        text = p.read_text(encoding="utf-8", errors="surrogateescape")
        new = retarget_text(text, code, data, stats)
        if new != text:
            changed += 1
            if not a.report:
                p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
    print(f"retarget: {changed} files; " + ", ".join(f"{k} {len(v)}" for k, v in stats.items()), file=sys.stderr)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- address literals

ENGINE_BLOCK = (0x008872E0, 0x0088B2E0)
ENGINE_DELTA = 0x00960070 - 0x008872E0
LITERAL = re.compile(r"(?<![A-Za-z0-9_])0x00([1-9a-fA-F][0-9a-fA-F]{5})(?![0-9A-Fa-fxX_])")


def retarget_literals(text, code, data, stats):
    """`0x00123456` literals that are Persona 4 retail addresses with a trusted twin (a unique identical function, or data reached by the twin
    functions' own references) become the Persona 3 address; any other literal stays and is counted. A constant that is not an address is
    unlikely to be in the map: its value has to be a function start or a location the twin code references."""
    def sub(m):
        v = int("00" + m.group(1), 16)
        if not 0x100000 <= v < 0x938A00:
            return m.group(0)
        a3 = code.get(v) or data.get(v)
        if a3 is None and v == P4_GP:
            a3 = P3_GP   # the global pointer itself
        if a3 is None and ENGINE_BLOCK[0] <= v < ENGINE_BLOCK[1]:
            a3 = v + ENGINE_DELTA   # RwEngineInstance: P4 0x008872E0 <-> P3 0x00960070, slot offsets inside it equal (331 consistent references)
        if a3 is None:
            stats["lit_unmapped"].add(m.group(0))
            return m.group(0)
        stats["lit_mapped"].add(m.group(0))
        return "0x%08X" % a3
    return LITERAL.sub(sub, text)
