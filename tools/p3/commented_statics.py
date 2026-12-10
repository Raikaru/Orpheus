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


def compute(decomp):
    """(the lines of config/port_symbols_statics.txt for this decomp, the number of statics found, the number placed)"""
    symbols = {}
    for f in SYMBOL_LISTS:
        p = decomp / "config" / f
        if p.is_file():
            for m in re.finditer(r"^(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", p.read_text(errors="replace"), re.M):
                symbols[m[1]] = int(m[2], 16)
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
        have = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
        if have and have[-1] == "":
            have.pop()
        if have == out:
            print("commented_statics: config/port_symbols_statics.txt is current (%d placed)" % nrows)
            return 0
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
