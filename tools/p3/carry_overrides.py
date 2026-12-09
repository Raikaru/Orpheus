#!/usr/bin/env python3
"""Carry Izanagi's identical-twin overrides to Persona 3 by address translation.

    python tools/p3/carry_overrides.py [--write] [--only ADDR,...]

An Izanagi override (`$IZANAGI_DIR/overrides/<p4addr>.c`, an Izanagi checkout) replaces the decomp definition at a `// FUN_<p4addr>` marker. When the P3 function at
the twin address is byte-identical after address masking (tools/p3/data/override_map.tsv, method norm-exact*), the same replacement is
correct there; this tool writes it to `overrides/<p3addr>.c` with every retail-address name retargeted (tools/p3/retarget.py).

An override is parked (not carried) when
  - its twin is not an identical one, the P3 target is claimed by several P4 functions, or it is a product hook (mods/Golden/battle sim);
  - the retargeted text still names a P4 address that has no P3 twin (`p4only_` tokens), or carries a retail-address literal;
  - the P3 decomp has no `// FUN_<p3addr>` marker.
The parked list, with the reason for each, is docs/p3/override-worklist.md.
"""
import argparse
import re
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
IZ_DIR = Path(os.environ.get("IZANAGI_DIR", ROOT / "izanagi"))   # an Izanagi checkout (its overrides/ are the input)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import retarget  # noqa: E402

EXACT = {"norm-exact", "norm-exact-ambig-resolved", "norm-prefix"}
LITERAL = re.compile(r"\b0x00([1-9a-fA-F][0-9a-fA-F]{5})\b")


def p3_markers(decomp):
    markers = {}
    pat = re.compile(r"^[ \t]*//[ \t]*FUN_([0-9A-Fa-f]{8})\b", re.M)
    for p in sorted((decomp / "src").rglob("*.c")):
        for m in pat.finditer(p.read_text(encoding="utf-8", errors="replace")):
            markers.setdefault(int(m.group(1), 16), []).append(p.relative_to(decomp).as_posix())
    return markers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--decomp", default=str(ROOT / "decomp"))
    a = ap.parse_args()
    code, data = retarget.load_map()
    collapsed = retarget.collapsed_targets()
    markers = p3_markers(Path(a.decomp))
    excluded = set()
    ex = ROOT / "config/excluded_units.txt"
    if ex.is_file():
        excluded = {l.split()[0] for l in ex.read_text().splitlines() if l.strip() and not l.startswith("#")}
    only = {int(x, 16) for x in a.only.split(",") if x}
    failed = set()
    ff = ROOT / "docs/p3/override-failed.tsv"
    if ff.is_file():
        failed = {l.split("	")[0] for l in ff.read_text().splitlines() if l.strip()}
    carried, parked = [], []
    rows = [l.split("\t") for l in (ROOT / "tools/p3/data/override_map.tsv").read_text().splitlines()[1:]]
    for f in rows:
        p4, name, sub, p3, p3name, method, conf, note = (f + [""] * 8)[:8]
        a4 = int(p4, 16)
        if only and a4 not in only:
            continue
        src = IZ_DIR / "overrides" / f"{p4}.c"
        if p4 in failed:
            parked.append((p4, name, sub, "carried, but it did not compile or link against Persona 3 (docs/p3/override-failed.tsv)"))
            continue
        if not src.is_file():
            continue
        kind = re.search(r"kind=([\w/-]+)", note)
        kind = kind.group(1) if kind else "?"
        if method not in EXACT or not p3:
            parked.append((p4, name, sub, f"no identical P3 twin ({method})"))
            continue
        a3 = int(p3, 16)
        if a3 in collapsed and a4 not in collapsed[a3]:
            parked.append((p4, name, sub, f"twin {p3} is claimed by several P4 functions"))
            continue
        if kind == "port-feature-hook":
            parked.append((p4, name, sub, "product hook (mods/Golden/battle sim/lockstep): not part of the base port"))
            continue
        if a3 not in markers:
            parked.append((p4, name, sub, f"P3 has no // FUN_{p3.upper()} marker"))
            continue
        if all(m in excluded for m in markers[a3]):
            parked.append((p4, name, sub, f"P3 marker FUN_{p3.upper()} is only in an excluded unit"))
            continue
        text = src.read_text(encoding="utf-8", errors="surrogateescape")
        stats = {k: set() for k in ("code_mapped", "code_unmapped", "data_mapped", "data_unmapped", "gp_mapped", "gp_unmapped")}
        new = retarget.retarget_text(text, code, data, stats)
        stats.update({'lit_mapped': set(), 'lit_unmapped': set()})
        new = retarget.retarget_literals(new, code, data, stats)
        bad = sorted(set(re.findall(r"p4only_\w+", new)))
        if bad:
            parked.append((p4, name, sub, "names P4 addresses with no P3 twin: " + " ".join(bad[:6])))
            continue
        lits = sorted(stats["lit_unmapped"])
        if lits:
            parked.append((p4, name, sub, "retail-address literals not retargeted: " + " ".join(lits[:6])))
            continue
        header = (f"/* Carried from Izanagi overrides/{p4}.c ({name}): P3 {p3} is its identical twin ({method}); retargeted by\n"
                  f" * tools/p3/carry_overrides.py. */\n")
        carried.append((p4, p3, name, sub, header + new))
    print(f"carry: {len(carried)} carried, {len(parked)} parked", file=sys.stderr)
    if a.write:
        out = ROOT / "overrides"
        out.mkdir(exist_ok=True)
        for p4, p3, name, sub, text in carried:
            (out / f"{p3}.c").write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
        lines = ["# Override worklist (Persona 3)", "",
                 "Izanagi's Persona 4 overrides that are *not* in `overrides/`, with the reason. Regenerate with",
                 "`python tools/p3/carry_overrides.py --write` (the carried set is rewritten, the parked list is this file).", "",
                 f"{len(carried)} carried, {len(parked)} parked.", "", "| P4 address | P4 name | subsystem | reason |", "|---|---|---|---|"]
        for p4, name, sub, why in parked:
            lines.append(f"| {p4} | {name} | {sub} | {why} |")
        Path(ROOT / "docs/p3").mkdir(parents=True, exist_ok=True)
        (ROOT / "docs/p3/override-worklist.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return carried, parked


if __name__ == "__main__":
    main()
