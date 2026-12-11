#!/usr/bin/env python3
"""config/port_symbols_statics.txt: the decomp's file-local variables that name their retail address in a trailing comment.

The Persona 3 decomp writes `static HCdvd* sFldFpcCdvd; // 007ce160` for a file-local object: the matching build's link order puts it there. The port compiles
the mirror as host code, so such a variable gets host storage, while retail code that reaches the same word by address (`lw $2, -0x4B90($gp)`, which the decomp
spells `iGpffffb470`, a *different* C name for the same word) and the translated functions (overrides/) see the retail image's copy: two objects for one word. New Game
crashed in K_Fldrc_Init on exactly that (the fpc request was stored in the static, the test read `iGpffffb470`).

A mutable (non-const) file-scope variable with a data address in its comment is listed here as `name 0xADDR data`; the mirror makes the definition global
(tools/p3_placed.py) and an `extern` (tools/p3_mirror.py externalize_named_data), and the tables step defines the name at the address, so there is one object. A name
that is defined twice with a comment (two units with their own static of one name), or that the decomp's symbol lists already place, is left alone.

The comment names the address in one of four spellings: `007ce160` / `0x007ce160`, `DAT_007ce338` / `D_007ce338`, the gp-relative Ghidra name `iGpffffb5f0`
(gp + (0xb5f0 - 0x10000)), or **another symbol that the decomp's lists place** (`static BrpParamWork* sBrpParam; // gBrpParamWork`: the same word as the
extern `gBrpParamWork`; the battle result's draw read the static, which nothing wrote, and drew a panel that its setup had not built).

    python tools/p3/commented_statics.py [--decomp decomp]          regenerate the file
    python tools/p3/commented_statics.py --check [--decomp decomp]  exit 1 when the file is stale (gen_port.py mirror runs it: a stale file fails the build)

A file-local `static` whose NAME the decomp's own symbol lists place (`sStartLinkEventSeqStarted = 0x007ce5ac;` in symbols_recovered.txt; gate 584 named seven that were
placeholder-named before, and a gp-named static was one object with the retail word through the placeholder spelling) is not in the file above (the lists place the name), but
the mirror never made its `static` definition global either: the rename would leave host storage for a retail word. config/port_symbols_named_statics.txt lists every such
static, `name placed` (gen_port.py makes the definition global, externalize_named_data makes it extern, the tables step places it) or `name local` (host storage, as before
the rename; reviewed, no retail code reaches the word); --check fails when the decomp has one the file does not list, or the file lists one the decomp does not have.
"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LO, HI = 0x5A2000, 0x9ACC80   # the retail data range (code and rodata below it stay host constants)
ATTR = r"(?:[ \t]*__attribute__\(\([^;=]*?\)\))*"
LINE_RE = re.compile(r"^static[ \t]+(?!inline\b|const\b)(?P<decl>[A-Za-z_][\w \t\*]*?[ \t\*](?P<name>\w+)(?:\[[^\]]*\])*)" + ATTR + r"[ \t]*(?:=[^;/]*)?;[ \t]*//[ \t]*(?P<comment>.*)$")
ADDR_RE = re.compile(r"^(?:(?:0x|DAT_|D_)?(?P<addr>[0-9A-Fa-f]{8})\b|[a-z]*Gpffff(?P<gp>[0-9a-f]{4})\b)")
EE_GP = 0x7D2CF0   # the retail global pointer: `iGpffffb5f0` is the word at gp + (0xb5f0 - 0x10000)
SYMBOL_LISTS = ("symbol_addrs.txt", "symbol_data_addrs.txt", "symbols_recovered.txt")


def comment_address(comment, symbols):
    """The retail address a static's trailing comment names, or None."""
    m = ADDR_RE.match(comment)
    if m:
        return int(m["addr"], 16) if m["addr"] else EE_GP + (int(m["gp"], 16) - 0x10000)
    first = re.match(r"[A-Za-z_]\w*", comment)
    if first and first[0] in symbols:
        return symbols[first[0]]
    return None


NAMED_STATIC_RE = re.compile(r"^static[ \t]+(?!inline\b)(?:const[ \t]+)?[A-Za-z_][\w \t\*]*?[ \t\*](\w+)(?:\[[^\]]*\])*(?:[ \t]*__attribute__\(\([^;=]*?\)\))*[ \t]*(?:=.*)?;")
NAMED_FILE = ROOT / "config" / "port_symbols_named_statics.txt"


def read_symbol_lists(decomp):
    symbols = {}
    for f in SYMBOL_LISTS:
        p = decomp / "config" / f
        if p.is_file():
            for m in re.finditer(r"^(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", p.read_text(errors="replace"), re.M):
                symbols[m[1]] = int(m[2], 16)
    return symbols


def named_statics(decomp):
    """{name: (address, decomp file)}: the file-scope `static` data definitions whose name the decomp's symbol lists place in the retail data range"""
    symbols = read_symbol_lists(decomp)
    found = {}
    for path in sorted((decomp / "src").rglob("*.c")):
        for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
            m = NAMED_STATIC_RE.match(line)
            if m and m[1] in symbols and LO <= symbols[m[1]] < HI and "(" not in re.sub(r"__attribute__\(\(.*?\)\)", "", line.split("//")[0].split("=")[0]):
                found.setdefault(m[1], (symbols[m[1]], path.relative_to(decomp).as_posix()))
    return found


def read_named_file():
    """{name: 'placed' | 'local'} of config/port_symbols_named_statics.txt"""
    rows = {}
    if NAMED_FILE.is_file():
        for n, raw in enumerate(NAMED_FILE.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.split("#", 1)[0].split()
            if not line:
                continue
            if len(line) != 2 or line[1] not in ("placed", "local") or line[0] in rows:
                raise SystemExit("%s:%d: expected `name placed|local` once per name, got %r" % (NAMED_FILE, n, raw))
            rows[line[0]] = line[1]
    return rows


def check_named(decomp):
    """0 when config/port_symbols_named_statics.txt lists exactly the decomp's symbol-listed statics"""
    have, want = read_named_file(), named_statics(decomp)
    bad = 0
    for n in sorted(set(want) - set(have)):
        print("commented_statics: unlisted named static: %s 0x%08X (%s): a static that the decomp's symbol lists place and the mirror does not make global is host storage for a retail word; add `%s placed` (or `local` with the reason) to config/port_symbols_named_statics.txt" % (n, want[n][0], want[n][1], n))
        bad += 1
    for n in sorted(set(have) - set(want)):
        print("commented_statics: stale named static: %s is no longer a static of the decomp that its symbol lists place" % n)
        bad += 1
    if not bad:
        print("commented_statics: config/port_symbols_named_statics.txt is current (%d placed, %d local)" % (sum(1 for v in have.values() if v == "placed"), sum(1 for v in have.values() if v == "local")))
    return bad


def compute(decomp):
    """(the lines of config/port_symbols_statics.txt for this decomp, the number of statics found, the number placed)"""
    symbols = read_symbol_lists(decomp)
    placed = set(symbols)
    found = {}
    for path in sorted((decomp / "src").rglob("*.c")):
        for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
            m = LINE_RE.match(line)
            if m and "(" not in line.split("//")[0].replace("__attribute__", "").replace("((", "").replace("))", ""):
                addr = comment_address(m["comment"].strip(), symbols)
                if addr is not None and LO <= addr < HI:
                    found.setdefault(m["name"], []).append((addr, path.relative_to(decomp).as_posix()))
    rows = []
    for name, sites in sorted(found.items()):
        if len(sites) > 1 or name in placed:
            continue
        rows.append("%s 0x%08X data  # %s" % (name, sites[0][0], sites[0][1]))
    out = ["# File-local retail variables the decomp places by a trailing address comment, made one object at that address (tools/p3/commented_statics.py; addresses only).",
           "# `name 0xADDR data  # decomp file`"] + rows
    return out, len(found), len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=str(ROOT / "decomp"))
    ap.add_argument("--check", action="store_true", help="write nothing: exit 1 when config/port_symbols_statics.txt is not what this decomp gives (a stale file leaves a placed static in host storage)")
    a = ap.parse_args()
    out, nfound, nrows = compute(Path(a.decomp))
    path = ROOT / "config" / "port_symbols_statics.txt"
    if a.check:
        named_bad = check_named(Path(a.decomp))
        have = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
        if have and have[-1] == "":
            have.pop()
        if have == out:
            print("commented_statics: config/port_symbols_statics.txt is current (%d placed)" % nrows)
            return 1 if named_bad else 0
        old, new = set(have), set(out)
        for l in sorted(old - new):
            print("commented_statics: stale row:   %s" % l)
        for l in sorted(new - old):
            print("commented_statics: missing row: %s" % l)
        print("commented_statics: config/port_symbols_statics.txt is stale for this decomp (a static the decomp places by its address comment gets host storage, a second object for one retail word): "
              "run `python tools/p3/commented_statics.py` and commit the file")
        return 1
    with open(path, "w", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("commented_statics: %d placed, %d skipped (duplicate or already placed)" % (nrows, nfound - nrows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
