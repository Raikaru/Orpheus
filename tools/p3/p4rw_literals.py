#!/usr/bin/env python3
"""Retarget the Persona 4 retail-address literals in the mirrored P4 RenderWare units (docs/p3/M2-REPORT.md).

Izanagi's RenderWare units carry `0x00xxxxxx` literals that are P4 retail addresses (`*(P4ListAllocFn *)0x008873F0` is the allocator slot of the engine
block, `0x00764890` a module offset). The library runs in the P3 address space, where those are other objects. After the P4 mirror, every such literal with an
exact twin (a function start with an identical P3 twin, a data address the identical twin functions reference, the RenderWare engine block) is rewritten
to the P3 address, in place, in the mirrored units under the build tree. Nothing is guessed: a literal with no exact twin is left and listed in
`p4rw_literals_unmapped.tsv` (most are plain constants such as 0x400000).

A gp-relative variable written as an address expression (`0x007690F0 - 21552`, or `P4_GP_WORD(-21848)` for a macro of that shape) is folded to its absolute
P4 address first: the displacement is a P4 distance, so the data map places the variable, not "the P3 gp plus the same distance".

    python tools/p3/p4rw_literals.py --gen BUILD/gen/p4rw --units config/p4rw_units.txt --p4 P4DECOMP --izanagi IZANAGI
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p4rw_bind  # noqa: E402
import retarget  # noqa: E402

# `0x00xxxxxx`, and the same address written without its leading zeros (`*(s32 *)(*(s32 *)0x007CEB28 + 0x887318)`, the engine block's limit word: the pass saw no such literal
# and the library read P4's block offset in P3's memory, so RxLockedPipeAddFragment failed "no room" for every fragment)
LITERAL = re.compile(r"(?<![A-Za-z0-9_])0x(?:00)?([0-9a-fA-F]{6})(?![0-9A-Fa-fxX_])")
P4_GP = retarget.P4_GP
NUM = r"(-?(?:0x[0-9a-fA-F]+|[0-9]+))"
GP = r"0x007690[Ff]0"
GP_EXPR = re.compile(GP + r"\s*([+-])\s*(?:\(\s*" + NUM + r"\s*\)|" + NUM + r")")
GP_MACRO = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)\([ \t]*(\w+)[ \t]*\)[ \t]*(.*" + GP + r"[ \t]*\+[ \t]*\(?[ \t]*\2[ \t]*\)?.*)$", re.M)


def fold_gp(text):
    def expr(m):
        d = int(m.group(2) or m.group(3), 0)
        return "0x%08X" % ((P4_GP + (d if m.group(1) == "+" else -d)) & 0xFFFFFFFF)

    macros = {}
    for m in GP_MACRO.finditer(text):
        macros[m.group(1)] = (m.group(2), m.group(3))
    for name, (param, body) in macros.items():
        def use(m, param=param, body=body):
            d = int(m.group(1), 0)
            folded = re.sub(GP + r"\s*\+\s*\(?\s*" + param + r"\s*\)?", "0x%08X" % ((P4_GP + d) & 0xFFFFFFFF), body)
            return folded.rstrip()
        text = re.sub(r"(?<![\w])" + re.escape(name) + r"\(\s*" + NUM + r"\s*\)", use, text)
    return GP_EXPR.sub(expr, text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", required=True)
    ap.add_argument("--units", required=True)
    ap.add_argument("--p4", required=True)
    ap.add_argument("--izanagi", required=True)
    a = ap.parse_args()
    res = p4rw_bind.Resolver(a.p4, a.izanagi)
    units = [l.strip() for l in Path(a.units).read_text().splitlines() if l.startswith("src/")]
    mapped = unmapped = 0
    rows = []
    for u in units:
        path = Path(a.gen) / "decomp" / u
        if not path.is_file():
            continue
        text = fold_gp(path.read_text(encoding="utf-8", errors="surrogateescape"))

        def sub(m):
            nonlocal mapped, unmapped
            v = int("00" + m.group(1), 16)
            if not 0x100000 <= v < 0x9ACC80:
                return m.group(0)
            a3 = res.code.get(v) or res.data.get(v)
            if a3 is None and retarget.ENGINE_BLOCK[0] <= v < retarget.ENGINE_BLOCK[1]:
                a3 = v + retarget.ENGINE_DELTA
            if a3 is None:
                unmapped += 1
                rows.append((u, text.count("\n", 0, m.start()) + 1, "0x%08x" % v))
                return m.group(0)
            mapped += 1
            return "0x%08X" % a3

        new = LITERAL.sub(sub, text)
        path.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
    Path(a.gen, "p4rw_literals_unmapped.tsv").write_text("".join("%s\t%d\t%s\n" % r for r in rows), encoding="utf-8")
    print(f"p4rw_literals: {mapped} literals retargeted, {unmapped} left (p4rw_literals_unmapped.tsv)", file=sys.stderr)


if __name__ == "__main__":
    main()
