#!/usr/bin/env python3
"""Izanagi's RenderWare clean layer (src/rwclean, docs/p3/RWCLEAN.md) bound to Persona 3.

The layer is game-agnostic C over the retail guest layouts. A game binds it in two places: bind/<game>.h gives the neutral RWC_* names their data addresses and
bind/<game>_fns.tsv maps each `// FUN_xxxxxxxx` marker (the Persona 4 address is the function's neutral id) to the game's address. Izanagi's
tools/rw_clean_bind.py derives both from an address map; Orpheus's maps are tools/p3/data/addrmap.tsv and the reviewed pairs of tools/p3/data/p4rw_manual.tsv.

    rwclean_bind.py regen --izanagi DIR    write config/rwclean/bind/p3.h and p3_fns.tsv (the pin's tool, Orpheus's maps)
    rwclean_bind.py check --izanagi DIR    the pin's files hash to config/rwclean_pin.txt, and the committed binding is what `regen` would write (CMake runs this)
    rwclean_bind.py pin   --izanagi DIR --commit HASH [--branch NAME]   write config/rwclean_pin.txt from a checkout of that commit
    rwclean_bind.py policy --izanagi DIR   print the selected subsystems' lists for CMake (config/rw_clean.json of the pin)

DIR is an Izanagi checkout (or `git archive`) at the pin: it needs src/rwclean, tools/rw_clean_bind.py and config/rw_clean.json. Nothing of it is copied into this repo.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG = ROOT / "config" / "rwclean"
PIN = ROOT / "config" / "rwclean_pin.txt"
ADDRMAP = ROOT / "tools" / "p3" / "data" / "addrmap.tsv"
MANUAL = ROOT / "tools" / "p3" / "data" / "p4rw_manual.tsv"
GAME = "p3"
# what the pin pins: the layer's sources and the binding tool; the manifest hashes LF-normalised bytes
PIN_GLOBS = ("src/rwclean/*.c", "src/rwclean/*.h", "src/rwclean/bind/*.h", "tools/rw_clean_bind.py", "config/rw_clean.json")
# `// FUN_<p4 addr>` binds a function both games have (the id is the Persona 4 address), `// FUN_P3_<p3 addr>` a function only Persona 3 has (the id is `p3_<addr>`, bound to that address: method p3only, Izanagi's tools/rw_clean_bind.py)
MARKER = re.compile(r"^[ \t]*//[ \t]*FUN_(P3_)?([0-9A-Fa-f]{8})\b[ \t]*(.*)$", re.M)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pin_files(izanagi):
    out = []
    for pattern in PIN_GLOBS:
        out += sorted(Path(izanagi).glob(pattern))
    return [p.relative_to(izanagi).as_posix() for p in out]


def read_pin():
    commit, rows = None, {}
    for line in PIN.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) >= 2 and f[0] == "commit":
            commit = f[1]
        elif len(f) == 3 and f[0] == "sha256":
            rows[f[2]] = f[1]
    return commit, rows


def verify_pin(izanagi):
    """Problems (a list of strings) between the checkout and config/rwclean_pin.txt."""
    commit, rows = read_pin()
    problems = []
    have = pin_files(izanagi)
    for rel in sorted(set(have) | set(rows)):
        p = Path(izanagi) / rel
        if rel not in rows:
            problems.append("%s is in the checkout but not in config/rwclean_pin.txt" % rel)
        elif not p.is_file():
            problems.append("%s is pinned but missing in the checkout" % rel)
        elif digest(p) != rows[rel]:
            problems.append("%s differs from the pin (commit %s)" % (rel, (commit or "?")[:10]))
    return problems


def emit(izanagi, out):
    """Izanagi's tools/rw_clean_bind.py emit with Orpheus's address map and the reviewed pairs of p4rw_manual.tsv (the tool's own --manual); returns (p3.h text, p3_fns.tsv text)."""
    tool = Path(izanagi) / "tools" / "rw_clean_bind.py"
    if b"--manual" not in tool.read_bytes():
        raise SystemExit("rwclean_bind: the pin's tools/rw_clean_bind.py has no --manual (Izanagi 16afe1c316): move the pin to a commit that has it")
    subprocess.run([sys.executable, str(tool), "emit", "--map", str(ADDRMAP), "--manual", str(MANUAL), "--game", GAME, "--out", str(out), "--root", str(izanagi)], check=True)
    b = Path(out) / "bind"
    return (b / (GAME + ".h")).read_bytes().replace(b"\r\n", b"\n"), (b / (GAME + "_fns.tsv")).read_bytes().replace(b"\r\n", b"\n")


def cmd_regen(a):
    with tempfile.TemporaryDirectory() as t:
        header, fns = emit(a.izanagi, t)
    (CONFIG / "bind").mkdir(parents=True, exist_ok=True)
    (CONFIG / "bind" / (GAME + ".h")).write_bytes(header)
    (CONFIG / (GAME + "_fns.tsv")).write_bytes(fns)
    print("rwclean_bind: wrote config/rwclean/bind/%s.h and config/rwclean/%s_fns.tsv" % (GAME, GAME))
    return 0


def cmd_check(a):
    problems = verify_pin(a.izanagi)
    with tempfile.TemporaryDirectory() as t:
        header, fns = emit(a.izanagi, t)
    for name, want, path in (("bind/%s.h" % GAME, header, CONFIG / "bind" / (GAME + ".h")), ("%s_fns.tsv" % GAME, fns, CONFIG / (GAME + "_fns.tsv"))):
        if not path.is_file() or path.read_bytes().replace(b"\r\n", b"\n") != want:
            problems.append("config/rwclean/%s is not what `tools/p3/rwclean_bind.py regen` writes from the pin and the address maps" % name)
    rows = read_fns(CONFIG / (GAME + "_fns.tsv"))
    for p4, (p3, status) in sorted(rows.items()):
        if status != "bound":
            problems.append("p3_fns.tsv: %s is %s (needs a reviewed pair in tools/p3/data/p4rw_manual.tsv)" % (p4, status))
    if problems:
        print("rwclean_bind: check failed:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    print("rwclean_bind: pin %s verified (%d files); the binding is current (%d functions, all bound)" % ((read_pin()[0] or "?")[:10], len(read_pin()[1]), len(rows)))
    return 0


def cmd_pin(a):
    files = pin_files(a.izanagi)
    lines = ["# The Izanagi RenderWare clean layer this tree builds against (docs/p3/RWCLEAN.md). `commit` is the Izanagi commit; the rows are the sha256 of each",
             "# input file with LF line ends (tools/p3/rwclean_bind.py check compares them at every configure). Regenerate: tools/p3/rwclean_bind.py pin --izanagi DIR --commit HASH",
             "commit %s" % a.commit]
    if a.branch:
        lines.append("branch %s" % a.branch)
    lines += ["sha256 %s %s" % (digest(Path(a.izanagi) / rel), rel) for rel in files]
    PIN.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("rwclean_bind: pinned %d files at %s" % (len(files), a.commit[:10]))
    return 0


def cmd_policy(a):
    """Lines `<key> [<subsystem>] <list>` for CMake (lists comma-separated): default, then per subsystem the sources, port_sources and units."""
    policy = json.loads((Path(a.izanagi) / "config" / "rw_clean.json").read_text(encoding="utf-8"))
    print("default " + ",".join(policy.get("default", [])))
    for sid, sub in policy["subsystems"].items():
        print("sources %s %s" % (sid, ",".join(sub["sources"])))
        print("port_sources %s %s" % (sid, ",".join(sub["port_sources"])))
        print("units %s %s" % (sid, ",".join(sub["units"])))
    return 0


# ---- the library side (tools/p3/p4rw_bind.py) ---------------------------------------------------------------------------------------------------------------

def read_fns(path):
    """{p4 function id (8 lowercase hex): (p3 address or '', status)} of config/rwclean/p3_fns.tsv."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        out[f[0].lower()] = (f[1].lower(), f[2])
    return out


def source_markers(src_dir, stems=None):
    """{id: function name} (the id is the P4 address, `p3_<addr>` for a `// FUN_P3_<addr>` marker) for the `// FUN_xxxxxxxx` markers of the layer's .c files: the name is the next definition (the same scan Izanagi's tables step uses).
    `stems` (the unit names of the selected subsystems' objects: rwc_matrix, ...) limits it to the sources the build compiles: the pinned tree holds the sources of subsystems
    that are not selected (plcore-*), whose functions this build does not own."""
    sys.path.insert(0, str(ROOT / "tools"))
    import gen_port  # noqa: E402
    out = {}
    for src in sorted(Path(src_dir).glob("*.c")):
        if stems is not None and src.stem not in stems:
            continue
        text = src.read_text(encoding="utf-8", errors="surrogateescape")
        for mk in MARKER.finditer(text):
            name = gen_port.marker_definition_name(text, mk.end())
            if not name:
                raise SystemExit("rwclean_bind: %s: no definition after FUN_%s%s" % (src.name, mk[1] or "", mk[2]))
            out[("p3_" if mk[1] else "") + mk[2].lower()] = name
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    for name, fn in (("regen", cmd_regen), ("check", cmd_check), ("pin", cmd_pin), ("policy", cmd_policy)):
        s = sub.add_parser(name)
        s.add_argument("--izanagi", required=True)
        if name == "pin":
            s.add_argument("--commit", required=True)
            s.add_argument("--branch")
        s.set_defaults(fn=fn)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
