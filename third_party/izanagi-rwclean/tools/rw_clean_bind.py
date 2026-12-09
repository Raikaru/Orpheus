#!/usr/bin/env python3
"""Bind the RenderWare clean layer (src/rwclean) to another game's program (docs/rw_clean.md, "Binding a game").

The layer names retail addresses in exactly two places: the `// FUN_xxxxxxxx` markers (the Persona 4 address is the
neutral function id) and the data symbols `D_xxxxxxxx` of bind/p4.h. A game binds by supplying a per-game function map
(p4 function id -> that game's address) and its own bind/<game>.h; this tool derives both from an address map.

  python tools/rw_clean_bind.py report --map addrmap.tsv [--subsystem math ...]
  python tools/rw_clean_bind.py emit   --map addrmap.tsv --game p3 --out <dir> [--subsystem ...]

The address map is tab separated: `p4addr kind p3addr method confidence` (kind code|data; comment lines start with #),
the format of Orpheus's tools/p3/data/addrmap.tsv. A function is `bound` when its method starts with norm-exact and its
confidence is high or medium (byte-identical after address masking); anything else is `review` (a human decides) and a
function with no row is `missing` (a game-only function needs its own id and implementation).
`emit` writes <out>/bind/<game>_fns.tsv (p4addr, game addr, status, method, confidence, name) and <out>/bind/<game>.h
(bind/p4.h with every data symbol re-addressed; an unmapped data symbol makes it fail).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# `// FUN_<p4 addr>` binds a function both games have; `// FUN_P3_<p3 addr>` is a function only Persona 3 has (id p3_<addr>, bound to that same address, method p3only)
MARKER = re.compile(r"^[ \t]*//[ \t]*FUN_(P3_)?([0-9A-Fa-f]{8})\b[ \t]*(.*)$", re.M)
DATA = re.compile(r"\bD_([0-9A-Fa-f]{8})\b")
TRUSTED = ("high", "medium")


def read_map(path):
    rows = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) < 5 or f[0] == "p4addr":
            continue
        rows[(f[1], f[0].lower())] = (f[2].lower(), f[3], f[4])
    return rows


def read_manual(path, rows):
    """Reviewed pairs (Orpheus tools/p3/data/p4rw_manual.tsv: `code|data <p4 addr> <game addr>  # why`) override the map."""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        f = line.split("#", 1)[0].split()
        if len(f) >= 3 and f[0] in ("code", "data"):
            rows[(f[0], f[1].lower())] = (f[2].lower(), "manual", "high")
    return rows


def policy(root=ROOT):
    return json.loads((Path(root) / "config/rw_clean.json").read_text(encoding="utf-8"))["subsystems"]


def markers(subsystems, root=ROOT):
    """{p4 address: (subsystem, source, note)} for the markers of the chosen subsystems' clean sources."""
    out = {}
    known = policy(root)
    for sub in subsystems or sorted(known):
        for src in known[sub]["sources"]:
            for m in MARKER.finditer((Path(root) / src).read_text(encoding="utf-8")):
                out[("p3_" if m[1] else "") + m[2].lower()] = (sub, src, m[3].strip())
    return out


def classify(rows, addr):
    if addr.startswith("p3_"):
        return "bound", addr[3:], "p3only", "high"
    row = rows.get(("code", addr))
    if row is None or not row[0].strip("0"):
        return "missing", "-", "-", "-"
    p3, method, conf = row
    status = "bound" if (method.startswith("norm-exact") or method == "manual") and conf in TRUSTED else "review"
    return status, p3, method, conf


def data_symbols(root=ROOT):
    text = (Path(root) / "src/rwclean/bind/p4.h").read_text(encoding="utf-8")
    return sorted({m[1].lower() for m in DATA.finditer(text)})


def report(rows, subsystems, root=ROOT):
    mk = markers(subsystems, root)
    counts = {"bound": 0, "review": 0, "missing": 0}
    lines = []
    for addr in sorted(mk):
        status, p3, method, conf = classify(rows, addr)
        counts[status] += 1
        if status != "bound":
            lines.append("%s %s %s %s %s %s" % (addr, mk[addr][0], status, p3, method, conf))
    data = {a: rows.get(("data", a)) for a in data_symbols(root)}
    dmiss = sorted(a for a, r in data.items() if r is None or r[2] not in TRUSTED)
    return counts, lines, dmiss, len(data)


def emit(rows, game, out, subsystems, root=ROOT):
    mk = markers(subsystems, root)
    bind = Path(out) / "bind"
    bind.mkdir(parents=True, exist_ok=True)
    with open(bind / ("%s_fns.tsv" % game), "w", encoding="utf-8", newline="\n") as f:
        f.write("# p4 function id -> %s address for the RenderWare clean layer (tools/rw_clean_bind.py emit); review rows need a decision\n" % game)
        f.write("# p4addr\t%saddr\tstatus\tmethod\tconfidence\tnote\n" % game)
        for addr in sorted(mk):
            status, g, method, conf = classify(rows, addr)
            f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (addr, g, status, method, conf, mk[addr][2]))
    text = (Path(root) / "src/rwclean/bind/p4.h").read_text(encoding="utf-8")
    missing = []

    def move(m):
        row = rows.get(("data", m[1].lower()))
        if row is None:
            missing.append(m[1].lower())
            return m[0]
        return "D_" + row[0].upper().rjust(8, "0")

    text = DATA.sub(move, text)
    if missing:
        raise SystemExit("rw_clean_bind: no data mapping for " + " ".join(sorted(set(missing))))
    text = text.replace("RWC_BIND_P4_H", "RWC_BIND_%s_H" % game.upper()).replace("Persona 4 (SLUS_217.82)", game).replace(
        "Interoperability facts", "Addresses in comments are the Persona 4 reference ids; the D_ names carry this game's.\n * Interoperability facts", 1)
    (bind / ("%s.h" % game)).write_text(text, encoding="utf-8", newline="\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("report", "emit"):
        s = sub.add_parser(name)
        s.add_argument("--map", required=True)
        s.add_argument("--manual", help="reviewed code|data pairs that override the map (p4rw_manual.tsv)")
        s.add_argument("--subsystem", action="append")
        s.add_argument("--root", default=str(ROOT))
        if name == "emit":
            s.add_argument("--game", required=True)
            s.add_argument("--out", required=True)
    a = p.parse_args(argv)
    rows = read_map(a.map)
    if a.manual:
        read_manual(a.manual, rows)
    if a.action == "report":
        counts, lines, dmiss, ndata = report(rows, a.subsystem, a.root)
        print("functions: %(bound)d bound, %(review)d review, %(missing)d missing" % counts)
        print("data symbols: %d, unmapped or untrusted: %s" % (ndata, " ".join(dmiss) or "none"))
        for line in lines:
            print(line)
        return 1 if counts["missing"] or dmiss else 0
    emit(rows, a.game, a.out, a.subsystem, a.root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
