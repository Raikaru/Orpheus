#!/usr/bin/env python3
"""gen_fields.py: generate fields.json, the field table of the retail oracle's state differ (state_diff.py), from the decomp headers.

    python tools/p3/oracle/gen_fields.py [--decomp DIR] [--out FILE] [--clang EXE] [--check]

How: one translation unit that includes the headers of the compared structs is compiled with clang for a 32-bit little-endian MIPS target
(`-fsyntax-only -Xclang -fdump-record-layouts`: the same type widths and alignments as the EE, pointers 4 bytes). The decomp's own `typedef char X[offsetof(..) == N ? 1 : -1]`
checks are compiled too, so a layout this tool dumps is a layout the decomp itself asserted. Nothing is copied by hand: the record table (every struct reachable from the
roots, every field with offset, size, element type and count), the symbol addresses (config/symbols_recovered.txt, symbol_addrs.txt, `static T name; // 007ce07c` in the sources) and the
flag names (g_flags.h `#define FLG_*`) come out of the decomp, so a rename or a new field follows by regenerating (`--check` says whether the committed fields.json is stale).

A root that names a symbol the decomp no longer has (renamed, or not yet named: the placeholder iGpffffba88) falls back to the address recorded here and is listed under
"unresolved" in fields.json (state_diff.py prints that list), so a rename is visible instead of silently breaking.
"""
import argparse, json, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_cfg

# What the differ compares. region name -> (symbol, record type, element count). Types are the decomp's own struct names.
ROOTS = {
    "gGlobalWork": ("gGlobalWork", "DatGlobal", 1),
    "gPcs":        ("gPcs", "DatPc", "PC_MAX"),
    "gMtScene":    ("gMtSceneData", "MtScene", 1),
}
# Records the tools read besides the roots (task list walk, RNG generator)
EXTRA_RECORDS = ["KwlnTask", "RpRandomGlobals", "FldUnit", "Model", "RwMatrix", "Battle", "BtlUnit", "BtlAction", "DatUnit"]   # task list walk, RNG, the hero's position (heropos in p2s.py), the battle (btl_state.py)
HEADERS = ["Main/g_data.h", "Kernel/Kwln/kwlnTask.h", "Scene/mt_scene.h", "pcId.h", "Kosaka/Field/k_unit.h", "Graphics/Model/mdlManager.h", "Battle/battle.h", "Battle/btlUnit.h", "Battle/btlAction.h", "Main/Battle/Data/datUnit.h"]
# Symbols the tools need: name -> fallback address (used only when the decomp has no such symbol: reported in "unresolved")
SYMBOLS = {
    "gGlobalWork": 0x00836200, "gPcs": 0x00833948, "gMtSceneData": 0x0095afc0, "gMtScene": 0x007cd540, "gFrameCount": 0x007ce108,
    "sRunningTaskHead": 0x007ce07c, "sStagedTaskHead": 0x007ce064,
    "rwGlobals": 0x00960070, "iGpffffba88": 0x007ce778, "gBtl": 0x007ce3ec, "gFldUnitsPc": 0x008717a0, "sMdlListTails": 0x009571f0,
}
# Constants that are not declared by a header: the retail value and where it comes from
# KwlnTask is declared `struct KwlnTask {..}` with a forward typedef; the others are typedefs
STRUCT_TAGS = {"KwlnTask", "Model", "FldUnit", "BtlUnit", "BtlAction", "Battle"}
RNG_WORDS = 31   # RpRandomSeed (src/rw/rprandom.c): the seed loop runs `while (j < 0x1f)` over the state array
CLANG_TARGET = "mipsel-unknown-linux-gnu"


def find_clang(opt):
    cands = [opt] if opt else ["clang", r"C:\msys64\mingw64\bin\clang.exe", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "toolchains", "llvm-mingw-20261006-ucrt-x86_64", "bin", "clang.exe")]
    for c in cands:
        try:
            subprocess.run([c, "--version"], capture_output=True, check=True)
            return c
        except (OSError, subprocess.CalledProcessError):
            continue
    sys.exit("no clang found (pass --clang)")


def read(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def rprandom_snippet(decomp):
    """the `typedef struct RpRandomGlobals {...} RpRandomGlobals;` of src/rw/rprandom.c (a unit-local type, not in a header)"""
    src = read(os.path.join(decomp, "src", "rw", "rprandom.c"))
    m = re.search(r"typedef struct RpRandomGlobals\s*\{.*?\}\s*RpRandomGlobals;", src, re.S)
    if not m:
        sys.exit("src/rw/rprandom.c: RpRandomGlobals not found")
    if "while (j < 0x1f)" not in src:
        sys.exit("src/rw/rprandom.c: RpRandomSeed no longer loops to 0x1f: re-measure RNG_WORDS")
    return m.group(0)


def build_tu(decomp, scalars=()):
    lines = ['#include "%s"' % h for h in HEADERS]
    lines.append(rprandom_snippet(decomp))
    # a sizeof forces clang to lay the record out (and so to dump it)
    for i, rec in enumerate(sorted({r[1] for r in ROOTS.values()} | set(EXTRA_RECORDS))):
        tag = "struct " if rec in STRUCT_TAGS else ""
        lines.append("char layout_probe_%d[sizeof(%s%s)];" % (i, tag, rec))
        # `typedef struct {..} Name;` records are not dumped under their own name: a wrapper makes clang expand them as a member
        lines.append("struct oracle_wrap_%s { %s%s m; };" % (rec, tag, rec))
        lines.append("char layout_wrap_%d[sizeof(struct oracle_wrap_%s)];" % (i, rec))
    for i, t in enumerate(scalars):
        lines.append("char sz_probe_%d[sizeof(%s)];" % (i, t))
    return "\n".join(lines) + "\n"


def clang_run(clang, decomp, tu, extra):
    with tempfile.NamedTemporaryFile("w", suffix=".c", delete=False, newline="\n") as f:
        f.write(tu)
        path = f.name
    try:
        p = subprocess.run([clang, "--target=" + CLANG_TARGET, "-I", os.path.join(decomp, "include"), "-w", "-x", "c", path] + extra,
                           capture_output=True, text=True)
    finally:
        os.unlink(path)
    if p.returncode != 0:
        sys.exit("clang failed (the decomp's own layout checks may have fired):\n" + p.stderr[-3000:])
    return p.stdout


LINE = re.compile(r"^\s*(\d+)(?::(\d+)-(\d+))?\s*\|( *)(.*)$")


def parse_layouts(text):
    """-> {record name: {"size", "align", "kind", "fields": [node]}}; node = {off, bits, type, name, children}"""
    recs, cur, stack = {}, None, []
    for raw in text.splitlines():
        if raw.startswith("*** Dumping AST Record Layout"):
            cur, stack = None, []
            continue
        m = re.match(r"^\s*\|\s*\[sizeof=(\d+), (?:dsize=\d+, )?align=(\d+)", raw)
        if m and cur is not None:
            cur["size"], cur["align"] = int(m.group(1)), int(m.group(2))
            continue
        m = LINE.match(raw)
        if not m:
            continue
        off, b0, b1, ind, rest = int(m.group(1)), m.group(2), m.group(3), len(m.group(4)), m.group(5)
        depth = ind // 2
        if depth == 0:
            kind, _, name = rest.partition(" ")
            cur = recs.setdefault(name.strip(), {"kind": kind, "size": 0, "align": 1, "fields": []})
            stack = [cur]
            continue
        if cur is None:
            continue
        if " " not in rest:
            continue
        ty, name = rest.rsplit(" ", 1)
        node = {"off": off, "type": ty.strip(), "name": name, "children": []}
        if b0 is not None:
            node["bits"] = [int(b0), int(b1)]
        del stack[depth:]
        parent = stack[-1]
        (parent["fields"] if "fields" in parent else parent["children"]).append(node)
        stack.append(node)
    return recs


def scalar_types(recs):
    out = set()
    def walk(nodes):
        for n in nodes:
            base, count, ptr = split_type(n["type"])
            if not ptr and base not in recs:
                out.add(base)
            walk(n["children"])
    for r in recs.values():
        walk(r["fields"])
    return sorted(out)


def split_type(t):
    """'struct DatUnit' / 'u8[3]' / 'DatPersonaWork[12]' / 'u16 *' -> (base type name, element count, is pointer)"""
    count = 1
    for d in re.findall(r"\[(\d+)\]", t):
        count *= int(d)
    base = re.sub(r"\[\d+\]", "", t).strip()
    ptr = "*" in base or "(" in base
    base = re.sub(r"^(struct|union|enum) ", "", base.replace("const ", "")).strip()
    return base, count, ptr


def resolve(recs, sizes):
    """simplify to the JSON records: direct fields with offset, size, kind (scalar/ptr/record), element type, count, element size"""
    out = {}
    def field(n):
        base, count, ptr = split_type(n["type"])
        # clang spells an anonymous struct with the path of the checkout it read: keep only the part from include/ on, so the table does not depend on where the decomp is
        f = {"name": n["name"], "off": n["off"], "ctype": re.sub(r"\(anonymous at [^)]*?(?=include/)", "(anonymous at ", n["type"]), "count": count}
        if "bits" in n:
            f["bits"] = n["bits"]
        if ptr:
            f.update(kind="ptr", elem=base, esize=4)
        elif base in recs:
            f.update(kind="record", elem=base, esize=recs[base]["size"])
        else:
            f.update(kind="scalar", elem=base, esize=sizes.get(base, 0))
        f["size"] = f["esize"] * count
        return f
    for name, r in recs.items():
        fields = []
        for n in r["fields"]:
            base, count, ptr = split_type(n["type"])
            if base.startswith("(") or "(unnamed" in base or "(anonymous" in n["type"]:
                # an anonymous member: flatten its children into the project
                for c in n["children"]:
                    fields.append(field(c))
                continue
            fields.append(field(n))
        out[name] = {"kind": r["kind"], "size": r["size"], "align": r["align"], "fields": fields}
    return out


def reachable(recs, roots):
    seen, todo = set(), list(roots)
    while todo:
        r = todo.pop()
        if r in seen or r not in recs:
            continue
        seen.add(r)
        def walk(nodes):
            for n in nodes:
                base, _, ptr = split_type(n["type"])
                if not ptr and base in recs:
                    todo.append(base)
                walk(n["children"])
        walk(recs[r]["fields"])
    return seen


SYMRE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*0x([0-9A-Fa-f]+)\s*;")


def read_symbols(decomp, wanted):
    found = {}
    for fn in ("symbols_recovered.txt", "symbol_addrs.txt"):
        p = os.path.join(decomp, "config", fn)
        if os.path.exists(p):
            for line in read(p).splitlines():
                m = SYMRE.match(line)
                if m and m.group(1) in wanted:
                    found.setdefault(m.group(1), int(m.group(2), 16))
    # `static KwlnTask* sRunningTaskHead;   // 007ce07c` style declarations (statics have no entry in the symbol tables)
    pending = [w for w in wanted if w not in found]
    if pending:
        decl = re.compile(r"^\s*(?:static\s+|extern\s+)?[\w\s\*]+?\b(\w+)(?:\[[^\]]*\])?\s*;\s*//\s*([0-9a-fA-F]{8})\b")
        for dp, _, files in os.walk(os.path.join(decomp, "src")):
            for fn in files:
                if not fn.endswith((".c", ".h")):
                    continue
                try:
                    text = read(os.path.join(dp, fn))
                except OSError:
                    continue
                if not any(w in text for w in pending):
                    continue
                for line in text.splitlines():
                    m = decl.match(line)
                    if m and m.group(1) in pending:
                        found.setdefault(m.group(1), int(m.group(2), 16))
    return found


def read_flag_names(decomp):
    names = {}
    for fn in ("include/g_flags.h",):
        for m in re.finditer(r"^#define\s+(FLG_[A-Z0-9_]+)\s+(\d+)\b", read(os.path.join(decomp, fn)), re.M):
            names[int(m.group(2))] = m.group(1)
    return names


def decomp_commit(decomp):
    try:
        return subprocess.run(["git", "-C", decomp, "log", "-1", "--format=%H %s"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def generate(decomp, clang):
    out = clang_run(clang, decomp, build_tu(decomp), ["-fsyntax-only", "-Xclang", "-fdump-record-layouts"])
    recs = parse_layouts(out)
    for name in [r[1] for r in ROOTS.values()] + EXTRA_RECORDS:
        w = recs.get("oracle_wrap_" + name)
        if name not in recs and w and w["fields"] and w["fields"][0]["children"]:
            recs[name] = {"kind": "struct", "size": w["size"], "align": w["align"], "fields": w["fields"][0]["children"]}
    types = scalar_types(recs)
    ir = clang_run(clang, decomp, build_tu(decomp, types), ["-S", "-emit-llvm", "-o", "-"])
    sizes = {}
    for i, t in enumerate(types):
        m = re.search(r"@sz_probe_%d\s*=.*?\[(\d+) x i8\]" % i, ir)
        if m:
            sizes[t] = int(m.group(1))
        else:
            m = re.search(r"@sz_probe_%d\s*=.*? (i\d+) " % i, ir)
            sizes[t] = int(m.group(1)[1:]) // 8 if m else 0
    want = {r[1] for r in ROOTS.values()} | set(EXTRA_RECORDS)
    keep = reachable(recs, want)
    missing = [w for w in want if w not in recs]
    if missing:
        sys.exit("records not found in the dump: %s" % missing)
    records = resolve({k: recs[k] for k in recs}, sizes)
    records = {k: records[k] for k in sorted(keep)}
    # constants
    pc_max = None
    m = re.search(r"\bPC_MAX\b", read(os.path.join(decomp, "include", "pcId.h")))
    ir2 = clang_run(clang, decomp, build_tu(decomp) + "char pc_max_probe[PC_MAX];\n", ["-S", "-emit-llvm", "-o", "-"])
    mm = re.search(r"@pc_max_probe\s*=.*?\[(\d+) x i8\]", ir2)
    pc_max = int(mm.group(1)) if mm else None
    if pc_max is None:
        sys.exit("PC_MAX not resolved")
    ir3 = clang_run(clang, decomp, build_tu(decomp) + "char model_type_max_probe[MODEL_TYPE_MAX];\n", ["-S", "-emit-llvm", "-o", "-"])
    mt = re.search(r"@model_type_max_probe\s*=.*?\[(\d+) x i8\]", ir3)
    if mt is None:
        sys.exit("MODEL_TYPE_MAX not resolved")
    syms = read_symbols(decomp, set(SYMBOLS))
    unresolved = sorted(n for n in SYMBOLS if n not in syms)
    addrs = {n: syms.get(n, SYMBOLS[n]) for n in sorted(SYMBOLS)}
    for n in sorted(SYMBOLS):
        if n in syms and syms[n] != SYMBOLS[n]:
            print("note: %s moved: %#x in the decomp, %#x recorded as fallback" % (n, syms[n], SYMBOLS[n]), file=sys.stderr)
    roots = {}
    for name, (sym, rec, cnt) in ROOTS.items():
        roots[name] = {"symbol": sym, "record": rec, "count": pc_max if cnt == "PC_MAX" else cnt}
    return {
        "generator": "tools/p3/oracle/gen_fields.py",
        "decomp": decomp_commit(decomp),
        "headers": HEADERS,
        "target": CLANG_TARGET,
        "roots": roots,
        "symbols": {k: "0x%08x" % v for k, v in addrs.items()},
        "unresolved": unresolved,
        "constants": {"PC_MAX": pc_max, "RNG_WORDS": RNG_WORDS, "MODEL_TYPE_MAX": int(mt.group(1))},
        "flagNames": {str(k): v for k, v in sorted(read_flag_names(decomp).items())},
        "records": records,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "fields.json"))
    ap.add_argument("--clang", default=None)
    ap.add_argument("--check", action="store_true", help="do not write: exit 1 when the committed fields.json differs from a fresh generation")
    a = ap.parse_args()
    decomp = os.path.abspath(a.decomp or oracle_cfg.get("decomp"))
    data = generate(decomp, find_clang(a.clang))
    text = json.dumps(data, indent=1, sort_keys=False) + "\n"
    if a.check:
        old = read(a.out) if os.path.exists(a.out) else ""
        o, n = json.loads(old) if old else {}, data
        o.pop("decomp", None); n = dict(n); n.pop("decomp", None)
        same = o == n
        print("fields.json is %s the decomp at %s" % ("current with" if same else "STALE against", data["decomp"][:60]))
        sys.exit(0 if same else 1)
    with open(a.out, "w", newline="\n", encoding="utf-8") as f:
        f.write(text)
    nf = sum(len(r["fields"]) for r in data["records"].values())
    print("%s: %d records, %d fields, %d symbols (%d unresolved: %s), %d flag names; decomp %s" % (
        a.out, len(data["records"]), nf, len(data["symbols"]), len(data["unresolved"]), ",".join(data["unresolved"]) or "-", len(data["flagNames"]), data["decomp"][:60]))


if __name__ == "__main__":
    main()
