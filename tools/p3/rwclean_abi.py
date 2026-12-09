#!/usr/bin/env python3
"""The 64-bit ABI table of the P4 RenderWare library with the rows of Izanagi's RenderWare clean layer on top (docs/p3/RWCLEAN.md "x64").

tools/port64/unit64.py merge makes one table of the library's units and drops a name that two definitions give different register classes (`ambiguous`). The layer defines the 51
functions it owns (and a few helpers) that the library also defines, so the table of the library's units is merged first (`--lib`) and this puts each layer definition over it: the layer
is the provider of those names in the build (the library's copies are weak or renamed, tools/p3/p4rw_bind.py). Where the rows differ in more than the `skip` flag it says so.

    rwclean_abi.py --lib abi_lib.json --layer rwc_a.abi.json [--layer ...] --out abi.json [--report FILE] [--src-dir <pin>/src/rwclean]

**The library's other names for an owned function.** The P4 library calls a function it shares with the layer by its own spelling (`func_003e1220` for
RwFreeListCreateAndPreallocateSpace; the layer's name for it is the API name) and tools/p3/p4rw_bind.py makes that name a second symbol of the layer's function (a jump thunk
on COFF), so every library caller reaches the layer. The table's row for the library's spelling is the row of the library's own definition: the matched C of the library
(`s32 func_003e1220(s32, ..., void *, s32)`: m2c's guest word result) where the layer returns `RwFreeList *`. The library units are compiled against that row, so 14 of them
stored the low 32 bits of the layer's host pointer as the list's guest word (`callq func_003e1220; movl %eax, 0x960070(%rcx,%rdx)`: right only because the guest block sits at a
multiple of 4 GB, src/platform/guest.c, and corrupt when the reservation falls back to any address). With `--src-dir` (the layer's sources: the `// FUN_xxxxxxxx` markers give each
function's Persona 4 id) every spelling the table has of an owned function takes the layer's row, and the report lists the rows it set
(`shadow`). tools/p3/rwclean_seam_abi.py checks that no such spelling differs.
"""
import argparse
import json
import re
import sys
from pathlib import Path


def shape(row):
    return (row.get("ret"), [(p["cls"], p.get("fn", False)) if p else None for p in row.get("params", [])], row.get("va"))


def shadow_names(src_dir, stems):
    """{p4 id: (layer function name, [other spellings])}: the layer's markers (the id of a `// FUN_xxxxxxxx` marker is the Persona 4 address) and the spellings of that address the
    library's symbol files and its matched C use (`func_<id>`, `FUN_<ID>`, `FUN_<id>`). (The library's API names of these functions are the layer's own names or have the same
    row; the inventory of the layer's facts also names the function at 0x003DC490 `sqrtf`, a libc name with a row of its own, so it is not read.)"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rwclean_bind
    out = {}
    for ident, name in rwclean_bind.source_markers(src_dir, stems).items():
        if ident.startswith("p3_"):
            continue
        out[ident] = (name, sorted({"func_" + ident, "FUN_" + ident.upper(), "FUN_" + ident} - {name}))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", required=True)
    ap.add_argument("--layer", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", default="")
    ap.add_argument("--src-dir", default="", help="the layer's sources (<pin>/src/rwclean): every spelling the table has of an owned function takes the layer's row")
    a = ap.parse_args()
    table = json.loads(Path(a.lib).read_text(encoding="utf-8"))
    lines, same, differ, new = [], 0, 0, 0
    for f in a.layer:
        for name, row in json.loads(Path(f).read_text(encoding="utf-8")).items():
            old = table.get(name)
            if old is None:
                new += 1
                lines.append(f"layer-only\t{name}")
            elif shape(old) == shape(row):
                same += 1
            else:
                differ += 1
                lines.append(f"differs\t{name}\t{json.dumps(shape(old))}\t->\t{json.dumps(shape(row))}")
            table[name] = row
    shadowed = 0
    if a.src_dir:
        stems = {Path(f).name[:-len(".c.abi.json")] for f in a.layer if Path(f).name.endswith(".c.abi.json")} or None
        for ident, (name, spellings) in sorted(shadow_names(a.src_dir, stems).items()):
            row = table.get(name)
            if row is None or row.get("skip"):
                continue
            for s in spellings:
                old = table.get(s)
                if old is not None and shape(old) != shape(row):
                    table[s] = row
                    shadowed += 1
                    lines.append(f"shadow\t{s}\t{json.dumps(shape(old))}\t->\t{json.dumps(shape(row))}\t({name})")
    text = json.dumps(table, sort_keys=True)
    out = Path(a.out)
    if not out.exists() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
    if a.report:
        Path(a.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rwclean_abi: {same} layer definitions with the library's row, {differ} with another class row (report), {new} only the layer's, {shadowed} other spellings of owned functions given the layer's row", file=sys.stderr)


if __name__ == "__main__":
    main()
