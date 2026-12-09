#!/usr/bin/env python3
"""Vendor stand-ins: the Persona 4 decomp's byte-matched C for the vendor functions (RenderWare, CRI, SCE, libc) that Persona 3 has no
compiled body for and whose Persona 4 twin is byte-identical after address masking (tools/p3/data/twinmap.tsv).

    python tools/p3/standins.py --p4 PATH/TO/Persona4-Decompilation --out BUILD/gen/standins [--groups renderware,cri,...]

For every Persona 3 vendor function that the build leaves as a trap (tools/p3/data/function_state.tsv: not byte-matched C), whose identical P4
twin is defined as C in the P4 decomp (a `// FUN_<p4addr>` marker followed by a definition, not an INCLUDE_ASM and not a NON_MATCHING gate), this
writes `<out>/<p3addr>.c`: the definition renamed `func_<p3addr>`, every retail-address name retargeted through the twin map
(tools/p3/retarget.py), plus the `extern` declarations of the data it names. tools/gen_port.py splices these like overrides (a real override in
overrides/ wins). They are generated into the build tree from the user's own checkout and never committed: the P4 decomp is read-only input.

A stand-in is dropped when its retargeted text still names a P4 address with no P3 twin (`p4only_`), carries a retail-address literal that has no
P3 twin, contains inline asm, or is listed in config/standins_deny.txt.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools"))
import retarget  # noqa: E402
import gen_port  # noqa: E402

DATA = ROOT / "tools" / "p3" / "data"
ENGINE_BLOCK = retarget.ENGINE_BLOCK if hasattr(retarget, "ENGINE_BLOCK") else (0x008872E0, 0x0088B2E0)
ENGINE_DELTA = 0x00960070 - 0x008872E0
DATA_NAME = re.compile(r"(?<![A-Za-z0-9_])(D|DAT|jtbl|PTR_DAT)_([0-9a-fA-F]{8})(?![A-Za-z0-9_])")
GP_NAME = re.compile(r"(?<![A-Za-z0-9_])(iGp|fGp)([0-9a-f]{8})(?![A-Za-z0-9_])")
ASM_RE = re.compile(r"\b(?:__asm__|__asm|asm)\b|\bsyscall\s*\(")


class DataMap(dict):
    """twin-ref data map plus the RenderWare engine block (P4 0x008872E0.. <-> P3 0x00960070.., offsets equal)."""
    def get(self, key, default=None):
        v = dict.get(self, key)
        if v is None and ENGINE_BLOCK[0] <= key < ENGINE_BLOCK[1]:
            return key + ENGINE_DELTA
        return v if v is not None else default


def p3_candidates(groups):
    """{p3addr: (group, kind)} of the vendor functions with no byte-matched C."""
    out = {}
    for line in (DATA / "function_state.tsv").read_text().splitlines():
        if not line or line.startswith(("#", "addr\t")):
            continue
        addr, group, kind, match, _size, _file = (line.split("\t") + [""] * 6)[:6]
        if group in groups and not (kind == "c" and match == "1"):
            out[int(addr, 16)] = (group, kind)
    return out


def p4_index(p4, sdk_source=False):
    """{p4addr: (definition text, prelude externs {name: line})} over the P4 decomp's src/: a marker followed by a plain definition."""
    index = {}
    for path in sorted((Path(p4) / "src").rglob("*.c")):
        # src/renderware is Criterion's SDK source as the decomp carries it: not a stand-in source (docs/rw_clean.md licensing note); the
        # retail-matched C of src/rw (decompiled from the executable) is.
        if not sdk_source and "renderware" in path.relative_to(Path(p4) / "src").parts[:1]:
            continue
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if "FUN_" not in text:
            continue
        externs = {}
        for m in re.finditer(r"(?m)^[ \t]*extern\b[^;{}\n]*;[ \t]*$", text):
            line = m.group(0).strip()
            mm = re.search(r"\b((?:D|DAT|jtbl|PTR_DAT)_[0-9a-fA-F]{8}|iGp[0-9a-f]{8}|fGp[0-9a-f]{8})\b", line)
            if mm:
                externs.setdefault(mm.group(1), line)
        for mk in gen_port.MARKER_RE.finditer(text):
            addr = int(mk[1], 16)
            region = gen_port._marker_definition_region(text, mk.end())
            if region is None:
                continue
            start, end = region
            body = text[start:end]
            if body.lstrip().startswith("#if") or ASM_RE.search(body):
                continue
            index.setdefault(addr, (body, externs, path.name))
    return index


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p4", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--groups", default="renderware,cri,sce,c_runtime")
    ap.add_argument("--report", default="")
    ap.add_argument("--sdk-source", action="store_true", help="also read src/renderware (Criterion's SDK source as the P4 decomp carries it)")
    a = ap.parse_args()
    groups = set(a.groups.split(","))
    code, data0 = retarget.load_map()
    data = DataMap(data0)
    collapsed = retarget.collapsed_targets()
    inv = {}
    for a4, a3 in code.items():
        inv.setdefault(a3, []).append(a4)
    deny = set()
    dp = ROOT / "config" / "standins_deny.txt"
    if dp.is_file():
        for raw in dp.read_text().splitlines():
            t = raw.split("#", 1)[0].split()
            if t:
                deny.add(int(t[0], 16))
    owned = {int(p.stem, 16) for p in (ROOT / "overrides").glob("*.c") if re.fullmatch(r"[0-9a-f]{8}", p.stem)}
    index = p4_index(a.p4, a.sdk_source)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.c"):
        old.unlink()
    cands = p3_candidates(groups)
    made, skipped = 0, {}
    rows = []
    for a3, (group, kind) in sorted(cands.items()):
        why = None
        a4s = inv.get(a3, [])
        if a3 in owned:
            why = "an override owns it"
        elif a3 in deny:
            why = "config/standins_deny.txt"
        elif len(a4s) != 1:
            why = "no unique identical P4 twin" if not a4s else "several P4 twins"
        elif a4s[0] not in index:
            why = "P4 has no C for it"
        if why:
            skipped.setdefault(why, []).append(a3)
            continue
        a4 = a4s[0]
        body, externs, fname = index[a4]
        stats = {k: set() for k in ("code_mapped", "code_unmapped", "data_mapped", "data_unmapped", "gp_mapped", "gp_unmapped", "lit_mapped", "lit_unmapped")}
        new = retarget.retarget_text(body, code, data, stats)
        new = retarget.retarget_literals(new, code, data, stats)
        bad = sorted(set(re.findall(r"p4only_\w+", new)))
        if bad:
            skipped.setdefault("names P4 addresses with no P3 twin", []).append(a3)
            rows.append((a3, "p4only: " + " ".join(bad[:5])))
            continue
        if stats["lit_unmapped"]:
            skipped.setdefault("retail-address literals not retargeted", []).append(a3)
            rows.append((a3, "literals: " + " ".join(sorted(stats["lit_unmapped"])[:5])))
            continue
        # the definition is renamed func_<p3addr> (the name the mirror binds); the P4 head names func_<p4addr> (retargeted to func_<p3addr>) or a real name
        head = re.search(r"\b(\w+)\s*\(", new)
        if head and head.group(1) != "func_%08x" % a3:
            new = new[:head.start(1)] + "func_%08x" % a3 + new[head.end(1):]
        decls = []
        for nm, line in externs.items():
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(nm) + r"(?![A-Za-z0-9_])", body):
                decls.append(retarget.retarget_literals(retarget.retarget_text(line, code, data, dict(stats)), code, data, dict(stats)))
        decls = [d for d in decls if "p4only_" not in d]
        text = (f"/* Vendor stand-in: P4 decomp {fname} FUN_{a4:08X}, the identical twin of P3 {a3:08X} (tools/p3/standins.py). Generated, not committed. */\n"
                + "\n".join(sorted(set(decls))) + ("\n" if decls else "") + new.rstrip("\n") + "\n")
        (out / f"{a3:08x}.c").write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
        made += 1
    print(f"standins: {made} written of {len(cands)} candidate P3 vendor functions; skipped: " +
          ", ".join(f"{len(v)} {k}" for k, v in sorted(skipped.items())), file=sys.stderr)
    if a.report:
        Path(a.report).write_text("".join("%08x\t%s\n" % r for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
