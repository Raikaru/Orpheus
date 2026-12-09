#!/usr/bin/env python3
"""The 64-bit ABI table where the P4 RenderWare library meets Persona 3 (docs/p3/WINDOWS.md "x64").

In the 64-bit model a direct call is adapted at compile time to the register classes (host pointer or integer/guest address) of the callee's *definition*
(tools/port64/unit64.py merge). A Persona 3 function that the P4 RenderWare library supplies (`E <p3 addr> <p4rw name>` in p4rw_bindings.tsv: the library's
function is the identical twin of the P3 function at that address) has no C definition in Persona 3, or only a draft that is not compiled, so the table has no row
for it, or the m2c row of the draft (`int RwEngineInit(int)`), while the library's own definition takes a host pointer as its first argument. Persona 3's callers
passed a guest address: the library read it as a host pointer (a crash in _rwMemoryOpen). This rewrites the rows of every Persona 3 name at an exported address to the
library definition's row.

    p4rw_abi.py --abi abi_merged.json --rw-abi p4rw/abi.json --bindings p4rw_bindings.tsv --decomp decomp --gen gen --out abi.json

Without bindings the table is copied unchanged."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--rw-abi", default="")
    ap.add_argument("--bindings", default="")
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--gen", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", default="")
    ap.add_argument("--rw-out", default="", help="also write the library's own table with the Persona 3 rows of its imports (`F` rows) set (the 64-bit library's second pass)")
    a = ap.parse_args()
    table = json.loads(Path(a.abi).read_text(encoding="utf-8"))
    changed, same, missing = 0, 0, 0
    lines = []
    if a.bindings and a.rw_abi and Path(a.bindings).is_file():
        import gen_port
        rw = json.loads(Path(a.rw_abi).read_text(encoding="utf-8"))
        names = gen_port.retail_function_names(Path(a.decomp), Path(a.gen), decl_names=True)
        by_addr = {}
        for n, addr in names.items():
            by_addr.setdefault(addr, []).append(n)
        for addr, stripped in gen_port.read_stripped_names(Path(a.gen)).items():
            by_addr.setdefault(addr, []).extend(n for n in stripped if n not in names)
        for line in Path(a.bindings).read_text().splitlines():
            f = line.split("\t")
            if len(f) != 3 or f[0] != "E":
                continue
            addr, lib = int(f[1], 16), f[2]
            bare = lib[len("p4rw_"):] if lib.startswith("p4rw_") else lib
            row = rw.get(bare)
            if row is None:
                missing += 1
                lines.append(f"no-row\t{addr:08x}\t{bare}")
                continue
            # (the decomp spells the address-named functions `FUN_004c0fd0` in lower case, the retail symbols `FUN_004C0FD0` in upper case)
            cands = set(by_addr.get(addr, [])) | {"func_%08x" % addr, "FUN_%08X" % addr, "FUN_%08x" % addr}
            # A Persona 3 function with a C definition of its own at the address (a translated override: 268 of the exports) is what the tables step binds the address to
            # (tools/gen_port.py native_for takes the P3 function before the library's twin): its row, not the library's, is what every name at the address takes.
            own = next((n for n in sorted(cands) if (table.get(n) or {}).get("own")), None)
            if own:
                row = {k: v for k, v in table[own].items() if k != "own"}
                lines.append(f"own	{addr:08x}	{own}	keeps its own definition's row")
            for n in cands:
                old = table.get(n)
                if (old or {}).get("own"):
                    continue            # (a name with a definition of its own keeps its row)
                if old == row:
                    same += 1
                    continue
                table[n] = row
                changed += 1
                lines.append(f"set\t{addr:08x}\t{n}\t{json.dumps(old, sort_keys=True)}\t->\t{json.dumps(row, sort_keys=True)}")
    if a.bindings and a.rw_abi and Path(a.bindings).is_file():
        # A name the mirror cut to a prototype (stripped_functions.tsv) and the library defines under the same name (`RwCameraBeginUpdate(RwCamera *)`) is bound by
        # name (tools/gen_port.py: `"p4rw_" + name in function_defs`), not through the address: the call reaches the library's own function, whose row is the
        # library's row of that name. (The address's other names keep the row of the identical-twin export: the table slot is the library's m2c-style wrapper
        # `func_003e8120(u32 camera)` there.)
        import gen_port
        by_name = 0
        named = {}
        for addr, stripped in gen_port.read_stripped_names(Path(a.gen)).items():
            named.setdefault(addr, set()).update(stripped)
        for addr, group in by_addr.items():
            named.setdefault(addr, set()).update(group)        # (every name of an address the library supplies: the symbol files' API names, `RpClumpStreamRead`)
        for addr, group in sorted(named.items()):
            for n in sorted(group):
                if n in rw and not re.fullmatch(r"(?:func|FUN)_[0-9a-fA-F]{8}\w*", n) and table.get(n) != rw[n] and not (table.get(n) or {}).get("own"):
                    table[n] = rw[n]
                    by_name += 1
                    lines.append(f"by-name	{addr:08x}	{n}	->	{json.dumps(rw[n], sort_keys=True)}")
        print(f"p4rw_abi: {by_name} stripped names bound to the library's own definition of the same name", file=sys.stderr)
    sys.path.insert(0, str(ROOT / "tools" / "port64"))
    import gptr_rewrite
    gptr_rewrite.resolve_thunks(table)     # (a thunk of a function the library supplies takes the library definition's row)
    if a.bindings and a.rw_abi and Path(a.bindings).is_file():
        # The library's functions under their linked names (`p4rw_RwCameraBeginUpdate`): the function table (tools/gen_port.py tables, sig_c) gives each target the signature
        # of its row, so a retail address bound to a library function (the E bindings) or a library function stored in guest memory is called through the register classes
        # it really has (an indirect call from translated code passes guest words; the library's functions take host pointers).
        # (an import of a Persona 3 function, `F p4rw_func_003bf1a0 <p3 addr>`, is an alias of what Persona 3 has there: that function's row)
        imported = {}
        for line in Path(a.bindings).read_text().splitlines():
            f = line.split("	")
            if len(f) == 3 and f[0] == "F":
                imported[f[1][len("p4rw_"):] if f[1].startswith("p4rw_") else f[1]] = int(f[2], 16)
        for bare, row in rw.items():
            if bare not in imported and not row.get("skip") and not row.get("va"):
                table["p4rw_" + bare] = row
        for bare, addr in imported.items():
            p3 = table.get("func_%08x" % addr)
            if p3 is not None and not p3.get("skip"):
                table["p4rw_" + bare] = {k: v for k, v in p3.items() if k != "own"}
    if a.rw_out:
        rwt = dict(rw) if a.bindings and a.rw_abi and Path(a.bindings).is_file() else {}
        nf = 0
        no_row = []
        if rwt:
            for line in Path(a.bindings).read_text().splitlines():
                f = line.split("	")
                if len(f) != 3 or f[0] != "F":
                    continue
                bare = f[1][len("p4rw_"):] if f[1].startswith("p4rw_") else f[1]
                row = table.get("func_%08x" % int(f[2], 16))
                if row is not None and rwt.get(bare) != row and not row.get("skip"):
                    rwt[bare] = row
                    nf += 1
                elif row is None or row.get("skip"):
                    # a Persona 3 function the library calls that has no definition row: a logged trap or an untranslated function, called with the
                    # register classes the library declares (nothing converts them: harmless for a trap, a defect for a translation)
                    no_row.append(f"import-no-row	{int(f[2], 16):08x}	{bare}	{'skip' if row else 'none'}")
        out_rw = Path(a.rw_out)
        text_rw = json.dumps(rwt, sort_keys=True)
        if not out_rw.exists() or out_rw.read_text(encoding="utf-8") != text_rw:
            out_rw.write_text(text_rw, encoding="utf-8")
        lines.extend(no_row)
        print(f"p4rw_abi: {nf} rows of the library's imports set from Persona 3's definitions, {len(no_row)} imports of the library have no Persona 3 row (report: import-no-row)", file=sys.stderr)
    # the aliases no name table reaches: the row of the target (config/abi_alias_rows.tsv)
    alias_rows = ROOT / "config" / "abi_alias_rows.tsv"
    if alias_rows.is_file():
        for line in alias_rows.read_text(encoding="utf-8").splitlines():
            f = line.split(chr(9))
            if len(f) >= 2 and not line.startswith("#") and f[1] in table and not table[f[1]].get("skip"):
                table[f[0]] = {k: v for k, v in table[f[1]].items() if k != "own"}
    out = Path(a.out)
    text = json.dumps(table, sort_keys=True)
    if not out.exists() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
    if a.report:
        Path(a.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"p4rw_abi: {changed} rows set from the library's definitions ({same} equal, {missing} exports without a row)", file=sys.stderr)


if __name__ == "__main__":
    main()
