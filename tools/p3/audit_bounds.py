#!/usr/bin/env python3
"""Array accesses the compiler can see leave their array (class 24 of docs/p3/bug-classes.md: "out-of-bounds the optimiser exploits").

MWCC does not treat an out-of-bounds subscript as undefined behaviour; clang -O2 does.  The decomp is written against MWCC, so a loop that walks twenty entries of a
ten-entry local array (retail does: it reads its own stack, `mdlFileFindListedCategory`) is compiled by clang into "the path that gets past the tenth entry cannot happen":
the event viewer attached the party's weapons to every NPC model of every event.  Three cheap, compiler-only checks find the sites clang itself can see; all run over every
unit of the mirror (gen/units.txt: the unit and its own flags) with the Linux i386 flags (--target-flags; the findings depend on the target, the ledger is for this one):

  WARN  clang's front end: -Warray-bounds -Warray-bounds-pointer-arithmetic (a constant subscript past the end of an array whose size the declaration gives)
  IR    the same unit at -O2 with -fsanitize=array-bounds -fsanitize-trap=array-bounds, emitted as LLVM IR: every subscript keeps a check whose failing edge is a call to
        llvm.ubsantrap.  An edge into a trap that no runtime index test guards is an access the optimiser PROVED out of bounds on a path it keeps (and, in the build without
        the sanitizer, a path it is free to delete).  Kinds of such an edge: `switch` (the trap is the default of a switch: the value set is exactly the table, mdlFile), `uncond-br`
        (an unconditional branch into the trap: a loop or a constant that runs past the end), `data-cmp` (the trap is one arm of a comparison of two non-constants: a loop bound
        or a count against the array), `trap-with-code` (a trap after other code in its block).  K_Assert is declared noreturn for this run (tools/p3/data/bounds_noreturn.h):
        the failing-assert path of `K_ASSERT(i < N); a[i]` is not an access the game makes.

  COPY  (2026-12-09) a call of the decomp's memcpy / memmove / memset (retail libc: config/symbol_addrs.txt names them) whose destination is a global object and whose length is NOT a
        constant: the shape of a file read into a fixed buffer (`memcpy(gFldEnemyTableBuffer, cdvd->fileMemory, cdvd->fileSize)`), which no index test, no sanitizer check and no constant-size
        warning sees: the object is declared 0x200 bytes, the file is 0x240.  The key is `COPY<TAB>unit<TAB>function@ADDR<TAB>memcpy:<destination>`; the ledger reason says what bounds the length
        (the file's size on the disc, a K_ASSERT, a count) and, as `max=N`, the largest number of bytes the copy can write: the audit then compares N with the declared size of the destination
        (the IR type of the global) and with the room up to the next named data symbol of the retail image (the port puts a decomp global at its retail address: the 0x40 bytes past a 0x200 array land
        in the retail's padding, not in a neighbour: bug-classes.md class 24, "gFldEnemyTableBuffer"), and fails when N is larger than the room.  A row without `max=N` is listed, not checked.

Neither is a proof of a bug: a count that is bounded by the game (a loop over `actionCount <= 6` entries) is also a loop the compiler sees.  Each finding is judged against
config/bounds_ledger.tsv (`class<TAB>unit<TAB>name<TAB>kind<TAB>count<TAB>reason[<TAB>when]`); a finding that is not in the ledger fails (the new access was written, or the decomp's
declaration changed under it: read the site, decide with retail's code whether the dimension is wrong, the access is a retail overflow or the count is bounded, and add the
row with the reason).  A ledger row that is no longer found is only reported (the decomp fixed the site; delete the row), unless --strict.  The columns:

  name  an IR row's function as `name@ADDR`, ADDR = its retail address (8 hex digits: the `// FUN_xxxxxxxx` marker line above the definition in the mirror, else the decomp's
        config/name_sources.txt; a FUN_xxxxxxxx / func_xxxxxxxx name is its own address).  A row is matched by ADDR when both sides have one, so a decomp rename of the function
        (every bump has some) does not turn a reviewed row into a new finding plus a stale row.  A WARN row's name is the array.
  kind  an IR row may list alternatives, `data-cmp|uncond-br`: the shape the optimiser gives one site (a count-bounded loop it unrolls behind the sanitizer's trap) changes with the
        compiler version; the site does not.
  when  optional, `clang>=N`: the site is only seen by clang N or newer (the build image's clang 19.1.7 does not see it; the msys2 clang 21 and llvm-mingw's clang 23 of a local
        Windows build do), so the row is reported stale only by such a clang.  The audit prints the clang it ran.

    python tools/p3/audit_bounds.py --gen BUILD/gen --root . [--clang clang] [--target-flags="--target=i386-linux-gnu -m32 -DP4_PC=1 ..."] [-j 2] [--report out.tsv] [--strict]
    python tools/p3/audit_bounds.py --gen BUILD/gen --root . --only mdlFile.c         # one unit, prints every finding
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import shlex
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADDR_NAME = re.compile(r"^(?:FUN|func|sub)_([0-9a-fA-F]{8})$")
DEFAULT_TARGET = "--target=i386-linux-gnu -m32 -DP4_PC=1 -mfpmath=sse -msse2 -ffp-contract=off -D_FILE_OFFSET_BITS=64"
BASE = ["-malign-double", "-DP4_DECOMP_UNIT=1", "-mno-implicit-float", "-O2", "-fno-strict-aliasing", "-fwrapv", "-fno-omit-frame-pointer", "-include", "p4pc/compat.h",
        "-Wno-error", "-Wno-int-conversion", "-Wno-incompatible-function-pointer-types", "-Wno-return-mismatch", "-Wno-everything", "-Warray-bounds", "-Warray-bounds-pointer-arithmetic",
        "-fsanitize=array-bounds", "-fsanitize-trap=array-bounds", "-gline-tables-only", "-S", "-emit-llvm", "-o", "-"]

WARN_RE = re.compile(r"^(\S+?):(\d+):(\d+): warning: (array index (-?\d+) is (?:past the end|before the beginning) of the array.*?)(?: \[-W[\w-]+\])?$")
NOTE_RE = re.compile(r"^\S+?:\d+:\d+: note: array '([^']+)' declared here")


def load_units(gen):
    units = []
    for ln in (Path(gen) / "units.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if "|" not in ln:
            continue
        path, flags = ln.split("|", 1)
        units.append((path, [f for f in flags.split("\t") if f]))
    return units


def unit_rel(path):
    return path.split("/gen/decomp/src/")[-1] if "/gen/decomp/src/" in path else path.rsplit("/", 1)[-1]


def debug_sites(ir):
    """(loc, file_of) of a module's `-gline-tables-only` metadata: loc[`!N`] = (line, scope, inlinedAt), file_of(scope) = the source file's name"""
    loc = {}
    for m in re.finditer(r"^!(\d+) = !DILocation\(line: (\d+), column: \d+, scope: !(\d+)(?:, inlinedAt: !(\d+))?", ir, re.M):
        loc[m.group(1)] = (int(m.group(2)), m.group(3), m.group(4))
    files = {m.group(1): m.group(2) for m in re.finditer(r'^!(\d+) = !DIFile\(filename: "([^"]*)"', ir, re.M)}
    scopes = {}
    for m in re.finditer(r"^!(\d+) = (?:distinct )?!DI(?:Subprogram|LexicalBlock|LexicalBlockFile)\((.*)\)$", ir, re.M):
        mf = re.search(r"\bfile: !(\d+)", m.group(2))
        mp = re.search(r"\bscope: !(\d+)", m.group(2))
        scopes[m.group(1)] = (mf.group(1) if mf else None, mp.group(1) if mp else None)

    def file_of(scope):
        for _ in range(12):
            e = scopes.get(scope)
            if not e:
                return "?"
            if e[0] and e[0] in files:
                return files[e[0]].rsplit("/", 1)[-1]
            scope = e[1]
        return "?"

    return loc, file_of


def parse_ir(ir):
    """-> list of (function, kind, `file:line` of the trapping access)"""
    loc, file_of = debug_sites(ir)

    def line_of(block_lines):
        for x in block_lines:
            if "@llvm.ubsantrap" in x or x.strip().startswith("unreachable"):
                md = re.search(r"!dbg !(\d+)", x)
                if md and md.group(1) in loc:
                    ln, sc, _ = loc[md.group(1)]
                    return "%s:%d" % (file_of(sc), ln)
        return "?"

    out = []
    for fm in re.finditer(r"^define [^\n]*@([\w.$]+)\(.*?^}", ir, re.S | re.M):
        fname, body = fm.group(1), fm.group(0)
        blocks, cur = {}, None
        for l in body.split("\n")[1:]:
            m = re.match(r"^([\w.$]+):", l)
            if m and not l.startswith(" "):
                cur = m.group(1)
                blocks[cur] = []
            elif cur is None and l.startswith(" "):
                cur = "%entry"
                blocks[cur] = [l]
            elif cur is not None:
                blocks[cur].append(l)
        traps = {b for b, ls in blocks.items() if any("@llvm.ubsantrap" in x for x in ls)}
        if not traps:
            continue
        defs = {}
        for ls in blocks.values():
            for x in ls:
                mm = re.match(r"\s*(%[\w.]+) = icmp (\w+) \S+ (\S+), (\S+)", x)
                if mm:
                    defs[mm.group(1)] = (mm.group(3).rstrip(","), mm.group(4).rstrip(","))
        seen = set()
        for b, ls in blocks.items():
            text = "\n".join(ls)
            term = next((x.strip() for x in reversed(ls) if x.strip() and not x.strip().startswith(("!", ";"))), "")
            if term.startswith("br label"):
                for t in re.findall(r"label %([\w.$]+)", term):
                    if t in traps:
                        seen.add((fname, "uncond-br", line_of(blocks[t])))
            sw = re.search(r"\bswitch\b.*?\]", text, re.S)
            if sw:
                for t in re.findall(r"label %([\w.$]+)", sw.group(0)):
                    if t in traps:
                        seen.add((fname, "switch", line_of(blocks[t])))
            for x in ls:
                mb = re.match(r"\s*br i1 (%[\w.]+), label %([\w.$]+), label %([\w.$]+)", x)
                if mb and ((mb.group(2) in traps) != (mb.group(3) in traps)):
                    d = defs.get(mb.group(1))
                    if d and d[0].startswith("%") and d[1].startswith("%"):
                        t = mb.group(2) if mb.group(2) in traps else mb.group(3)
                        seen.add((fname, "data-cmp", line_of(blocks[t])))
        for b in traps:
            real = [x for x in blocks[b] if x.strip() and not x.strip().startswith(("!", ";", "tail call void @llvm.ubsantrap", "unreachable", "call void @llvm.ubsantrap")) and "dbg" not in x]
            if real:
                seen.add((fname, "trap-with-code", line_of(blocks[b])))
        out.extend(sorted(seen))
    return out


def split_args(text):
    """the top-level, comma-separated operands of an IR call's argument list"""
    out, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{<":
            depth += 1
        elif ch in ")]}>":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return out


def global_types(ir):
    """name -> the IR type of the object (`[8 x %struct.YUnitRadius]`) of every global the module declares or defines"""
    out = {}
    for m in re.finditer(r"^@([\w.$]+) = [^\n]*?\b(?:global|constant) (.*)$", ir, re.M):
        rest = m.group(2)
        if rest[:1] in "[{<":
            opener = rest[:2] if rest.startswith("<{") else rest[0]
            closer = {"[": "]", "{": "}", "<{": "}>"}[opener]
            depth, i = 0, 0
            while i < len(rest):
                if rest.startswith(opener, i) and opener != closer:
                    depth += 1
                    i += len(opener)
                    continue
                if rest.startswith(closer, i):
                    depth -= 1
                    i += len(closer)
                    if depth == 0:
                        break
                    continue
                i += 1
            out[m.group(1)] = rest[:i]
        else:
            out[m.group(1)] = re.split(r"[ ,]", rest, maxsplit=1)[0]
    return out


def type_layout(ty, structs, depth=0):
    """(size, alignment) of an IR type under the i386 data layout (i64 and double aligned to 4: clang spells a -malign-double struct as a packed one with explicit padding), None when unknown"""
    ty = ty.strip()
    if depth > 12:
        return None
    m = re.fullmatch(r"i(\d+)", ty)
    if m:
        n = (int(m.group(1)) + 7) // 8
        return (n, min(n, 4)) if n else None
    if ty in ("ptr", "float"):
        return (4, 4)
    if ty == "double":
        return (8, 4)
    m = re.fullmatch(r"\[(\d+) x (.*)\]", ty, re.S)
    if m:
        inner = type_layout(m.group(2), structs, depth + 1)
        if inner is None:
            return None
        return (int(m.group(1)) * ((inner[0] + inner[1] - 1) // inner[1] * inner[1]), inner[1])
    if ty.startswith("<{") and ty.endswith("}>"):
        total = 0
        for e in split_args(ty[2:-2]) if ty[2:-2].strip() else []:
            lay = type_layout(e, structs, depth + 1)
            if lay is None:
                return None
            total += lay[0]
        return (total, 1)
    if ty.startswith("{") and ty.endswith("}"):
        off, big = 0, 1
        for e in split_args(ty[1:-1]) if ty[1:-1].strip() else []:
            lay = type_layout(e, structs, depth + 1)
            if lay is None:
                return None
            off = (off + lay[1] - 1) // lay[1] * lay[1] + lay[0]
            big = max(big, lay[1])
        return ((off + big - 1) // big * big, big)
    if ty.startswith("%"):
        body = structs.get(ty)
        return type_layout(body, structs, depth + 1) if body else None
    return None


def parse_copies(ir, funcs):
    """-> list of (function, `libc function:global`, `file:line`, the global's IR type and its size in bytes): calls of the decomp's memcpy / memmove / memset (`funcs`: {the mirror's name of the retail function: its C name},
    e.g. {"func_00521250": "memcpy"}) whose destination is a global object (directly, or through constant-offset GEPs) and whose length is not a constant.  A copy of a constant length is
    checked by the compiler (and by a reader); one of a run-time length into a fixed object is the file-read shape, which nothing else sees."""
    loc, file_of = debug_sites(ir)
    gtype = global_types(ir)
    structs = {m.group(1): m.group(2).strip() for m in re.finditer(r"^(%[\w.$]+) = type (.*)$", ir, re.M)}
    out = []
    for fm in re.finditer(r"^define [^\n]*@([\w.$]+)\(.*?^}", ir, re.S | re.M):
        fname, body = fm.group(1), fm.group(0)
        base = {}
        for m in re.finditer(r"^\s*(%[\w.]+) = (?:getelementptr|bitcast|addrspacecast)(?: inbounds| nuw| nusw)*[^\n]*?(?:ptr|\)) (@[\w.$]+|%[\w.]+)(?:[,)]|$)", body, re.M):
            base[m.group(1)] = m.group(2)
        for m in re.finditer(r"^\s*(?:%[\w.]+ = )?(?:tail |musttail |notail )?call [^\n@]*@([\w.$]+)\((.*)\)(?: #\d+)?(?:, !dbg !(\d+))?\s*$", body, re.M):
            callee, argstr, dbg = m.groups()
            if callee not in funcs:
                continue
            args = split_args(argstr)
            if len(args) < 3 or re.fullmatch(r"-?\d+", args[2].split()[-1]):
                continue
            g = re.search(r"@([\w.$]+)", args[0])
            reg = args[0].split()[-1]
            for _ in range(6):
                if g or not reg.startswith("%") or reg not in base:
                    break
                reg = base[reg]
                if reg.startswith("@"):
                    g = re.match(r"@([\w.$]+)", reg)
            if not g or g.group(1) not in gtype:
                continue
            site = "?"
            if dbg and dbg in loc:
                ln, sc, _ = loc[dbg]
                site = "%s:%d" % (file_of(sc), ln)
            lay = type_layout(gtype[g.group(1)], structs)
            out.append((fname, "%s:%s" % (funcs[callee], g.group(1)), site, "%s declared %s" % (gtype[g.group(1)], "0x%x" % lay[0] if lay and lay[0] else "unsized")))
    return sorted(set(out))


def scan_unit(job):
    clang, target, noret, root, path, flags, cache, ckey, copyfns = job
    cfile = Path(cache) / ckey if cache else None
    if cfile is not None and cfile.is_file():
        try:
            d = json.loads(cfile.read_text(encoding="utf-8"))
            return path, [tuple(x) for x in d["findings"]], (0, "")
        except (OSError, ValueError, KeyError):
            pass
    cmd = [clang] + shlex.split(target) + ["-include", str(noret), "-I" + str(Path(root) / "include")] + BASE + flags + [path]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    findings = []
    lines = r.stderr.split("\n")
    for i, l in enumerate(lines):
        m = WARN_RE.match(l)
        if m:
            arr = "?"
            for nxt in lines[i + 1:i + 6]:
                n = NOTE_RE.match(nxt)
                if n:
                    arr = n.group(1)
                    break
            findings.append(("WARN", unit_rel(path), arr, "const-index", Path(m.group(1)).name + ":" + m.group(2) + " " + m.group(4)))
    for fname, kind, line in parse_ir(r.stdout):
        findings.append(("IR", unit_rel(path), fname, kind, line))
    for fname, kind, line, gtype in parse_copies(r.stdout, copyfns):
        findings.append(("COPY", unit_rel(path), fname, kind, "%s %s" % (line, gtype)))
    if cfile is not None and not r.returncode:
        try:
            cfile.write_text(json.dumps({"findings": findings}), encoding="utf-8")
        except OSError:
            pass
    return path, findings, (r.returncode, r.stderr[-300:] if r.returncode else "")


def split_name(field):
    """`name@ADDR` -> (name, lower-case ADDR or ""); a FUN_/func_ name is its own address"""
    name, _, addr = field.partition("@")
    if not addr:
        m = ADDR_NAME.match(name)
        addr = m.group(1) if m else ""
    return name, addr.lower()


def clang_major(clang):
    try:
        out = subprocess.run([clang, "--version"], capture_output=True, text=True).stdout
    except OSError:
        return 0
    m = re.search(r"clang version (\d+)", out)
    return int(m.group(1)) if m else 0


def copy_functions(root):
    """{the mirror's name of a retail libc copy function: its C name}: the decomp's memcpy / memmove / memset (config/symbol_addrs.txt `memcpy = 0x00521250; // type:func`), as `func_00521250` / `FUN_00521250`"""
    out = {}
    p = Path(root) / "decomp" / "config" / "symbol_addrs.txt"
    if p.is_file():
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^(memcpy|memmove|memset)\s*=\s*0x([0-9a-fA-F]{8});\s*//\s*type:func", ln)
            if m:
                out["func_%08x" % int(m.group(2), 16)] = m.group(1)
                out["FUN_%08X" % int(m.group(2), 16)] = m.group(1)
    return out


def name_source_addrs(root):
    """name -> address from the decomp's config/name_sources.txt (`name ADDR source: why`)"""
    out = {}
    p = Path(root) / "decomp" / "config" / "name_sources.txt"
    if p.is_file():
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^(\w+)\s+([0-9a-fA-F]{8})\b", ln)
            if m:
                out.setdefault(m.group(1), m.group(2).lower())
    return out


def unit_definitions(path):
    """name -> address of the function definitions of a mirror unit that have one (audit_returns.definitions: the name, else the `// FUN_xxxxxxxx` line above the definition)"""
    try:
        import audit_returns
        return {d[0]: "%08x" % d[3] for d in audit_returns.definitions(Path(path), {}) if d[3] is not None}
    except (ImportError, OSError) as e:
        print("audit_bounds: no addresses for %s: %s" % (path, e), file=sys.stderr)
        return {}


def annotate(findings, unit_paths, root):
    """An IR or COPY finding's function becomes `name@ADDR` when its retail address is known and is not in the name: the key of a ledger row then survives the decomp's renames"""
    names = name_source_addrs(root)
    defs = {}
    out = []
    for c, u, n, k, d in findings:
        if c in ("IR", "COPY") and "@" not in n:
            name, addr = split_name(n)
            if not addr:
                if u not in defs:
                    defs[u] = unit_definitions(unit_paths[u]) if u in unit_paths else {}
                addr = defs[u].get(name) or names.get(name) or ""
                if addr:
                    n = "%s@%s" % (name, addr)
        out.append((c, u, n, k, d))
    return sorted(set(out))


def data_symbols(root):
    """(by_name, starts): the retail-image data symbols of the decomp (config/symbols_recovered.txt, symbol_addrs.txt: `name = 0xADDR; // type:data [size:N]`) and of the port's
    placement rows (config/port_symbols*.txt: `name 0xADDR data`).  by_name = {name: (address, size or None)}, starts = [(address, name)] sorted: the named objects of the image, whose
    next address bounds a copy that runs past its declaration (the port puts a decomp global at its retail address, so the bytes after an array are the next retail object)"""
    by_name = {}
    for fname in ("symbols_recovered.txt", "symbol_addrs.txt"):
        p = Path(root) / "decomp" / "config" / fname
        if p.is_file():
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.match(r"^\s*(\w+)\s*=\s*0x([0-9a-fA-F]+);\s*//\s*type:data(?:\s+size:(0x[0-9a-fA-F]+|\d+))?", ln)
                if m:
                    by_name.setdefault(m.group(1), (int(m.group(2), 16), int(m.group(3), 0) if m.group(3) else None))
    for fname in ("port_symbols.txt", "port_symbols_manual.txt", "port_symbols_statics.txt"):
        p = Path(root) / "config" / fname
        if p.is_file():
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.match(r"^(\w+)\s+0x([0-9a-fA-F]+)\s+data\b", ln)
                if m:
                    by_name.setdefault(m.group(1), (int(m.group(2), 16), None))
    return by_name, sorted((a, n) for n, (a, _) in by_name.items())


def image_room(name, symbols):
    """(address, bytes up to the next named data symbol, that symbol, the symbol list's own size) of a retail-image global, None when the name has no retail address"""
    by_name, starts = symbols
    if name in by_name:
        addr, size = by_name[name]
    else:
        m = re.fullmatch(r"(?:D|DAT|PTR_DAT)_([0-9A-Fa-f]{8})", name)
        if not m:
            return None
        addr, size = int(m.group(1), 16), None
    nxt = next(((a, n) for a, n in starts if a > addr), None)
    return addr, (nxt[0] - addr if nxt else None), (nxt[1] if nxt else None), size


class Row:
    def __init__(self, f):
        self.cls, self.unit, self.field, kind, count, self.reason = f[:6]
        self.name, self.addr = split_name(self.field)
        self.kinds = set(kind.split("|"))
        self.kind = kind
        self.count = int(count)
        mm = re.search(r"\bmax=(0x[0-9a-fA-F]+|\d+)", self.reason)
        self.max = int(mm.group(1), 0) if mm else None
        self.when = f[6].strip() if len(f) > 6 else ""
        self.min_clang = 0
        if self.when:
            m = re.fullmatch(r"clang>=(\d+)", self.when)
            if not m:
                print("bounds ledger: bad `when` (clang>=N):", self.when, "in the row", self.field, file=sys.stderr)
                sys.exit(2)
            self.min_clang = int(m.group(1))

    def matches(self, cls, unit, name, addr, kind):
        if self.cls != cls or self.unit != unit or kind not in self.kinds:
            return False
        if self.addr and addr:
            return self.addr == addr
        return self.name == name

    def text(self):
        return "\t".join((self.cls, self.unit, self.field, self.kind))


def load_ledger(p):
    rows = []
    if not Path(p).is_file():
        return rows
    for ln in Path(p).read_text(encoding="utf-8").splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        f = ln.split("\t")
        if len(f) < 6:
            print("bounds ledger: bad row (need 6 tab-separated fields):", ln[:100], file=sys.stderr)
            sys.exit(2)
        rows.append(Row(f))
    return rows


def check_copies(copy_rows, detail, symbols):
    """The COPY rows against the memory the copy can reach.  A row says `max=N`: the most bytes the copy writes (the file's size on the disc, the K_ASSERT bound, the count times the entry
    size).  The destination's declared size is the IR type of the global; its room is the distance to the next named retail-image data symbol (the port places the decomp's globals at
    their retail addresses: past a declaration the bytes are the next object, or the retail image's padding).  N larger than the room reaches a neighbour (or, for a global without a retail
    address, N larger than the declaration leaves it): fails.  N past the declaration but inside the room is listed with the neighbour (retail's own layout: bug-classes.md class 24)."""
    bad = 0
    for (c, u, n, k), row in copy_rows:
        fn, dest = k.split(":", 1)
        decl = None
        for d in detail[(c, u, n, k)]:
            m = re.search(r"declared (0x[0-9a-f]+)", d)
            if m:
                decl = int(m.group(1), 0)
        room = image_room(dest, symbols)
        if row.max is None:
            print("  COPY %-26s %-44s -> %-22s declared %-8s no max= in the ledger row: listed, not checked" % (u, n, dest, hex(decl) if decl else "unsized"))
            continue
        where = "declared %s, max %s" % (hex(decl) if decl else "unsized", hex(row.max))
        if room is not None and room[1] is not None:
            where += ", retail image 0x%08x: %s to %s" % (room[0], hex(room[1]), room[2])
            limit = room[1]
        elif room is not None:
            where += ", retail image 0x%08x: no named symbol after it" % room[0]
            limit = None
        else:
            where += ", not a retail-image symbol"
            limit = decl
        if limit is not None and row.max > limit:
            print("  COPY %s %s -> %s: %s: THE COPY REACHES THE NEXT OBJECT (max %s > %s)" % (u, n, dest, where, hex(row.max), hex(limit)))
            bad += 1
        else:
            note = "  past the declared size, inside the retail image's room" if decl and row.max > decl else ""
            print("  COPY %-26s %-44s -> %-22s %s%s" % (u, n, dest, where, note))
    if bad:
        print("audit_bounds: %d COPY row(s) whose max= reaches past the object's room (docs/p3/bug-classes.md class 24): fix the declaration, or the row's max=" % bad)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gen", required=True, help="build/gen (units.txt and decomp/ of the mirror)")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="the Orpheus checkout (include/ for p4pc/compat.h)")
    ap.add_argument("--clang", default="clang")
    ap.add_argument("--target-flags", default=DEFAULT_TARGET)
    ap.add_argument("--ledger", default=str(HERE.parent.parent / "config" / "bounds_ledger.tsv"))
    ap.add_argument("-j", type=int, default=2)
    ap.add_argument("--cache", help="directory of per-unit results (key: the unit's text, its flags, every header of the mirror, this tool and the compiler's name): only changed units are compiled again")
    ap.add_argument("--only", action="append", default=[], help="substring of a unit path (repeatable); no ledger check")
    ap.add_argument("--report", help="write every finding as TSV (class, unit, name, kind, detail)")
    ap.add_argument("--strict", action="store_true", help="a ledger row that is no longer found fails too")
    ap.add_argument("--write-ledger", help="write the findings as a ledger skeleton (reasons to be filled in) and exit 0")
    a = ap.parse_args()

    noret = HERE / "data" / "bounds_noreturn.h"
    units = load_units(a.gen)
    if a.only:
        units = [u for u in units if any(o in u[0] for o in a.only)]
    copyfns = copy_functions(a.root)
    ckeys = {}
    if a.cache:
        Path(a.cache).mkdir(parents=True, exist_ok=True)
        hh = hashlib.sha1()
        for hp in sorted((Path(a.gen) / "decomp" / "include").rglob("*")):
            if hp.is_file():
                hh.update(str(hp.relative_to(a.gen)).encode() + hp.read_bytes())
        for hp in sorted((Path(a.root) / "include" / "p4pc").rglob("*.h")):
            hh.update(str(hp.name).encode() + hp.read_bytes())
        hh.update(Path(__file__).read_bytes() + noret.read_bytes() + a.target_flags.encode() + a.clang.encode() + repr(sorted(copyfns.items())).encode())
        try:
            hh.update(subprocess.run([a.clang, "--version"], capture_output=True, text=True).stdout.encode())
        except OSError:
            pass
        for p, f in units:
            try:
                u = hashlib.sha1(hh.digest() + Path(p).read_bytes() + "\t".join(f).encode()).hexdigest()
            except OSError:
                u = ""
            ckeys[p] = u
    jobs = [(a.clang, a.target_flags, noret, a.root, p, f, a.cache if ckeys.get(p) else None, ckeys.get(p, ""), copyfns) for p, f in units]
    allf, failed = [], []
    with cf.ThreadPoolExecutor(a.j) as ex:
        for path, findings, (rc, err) in ex.map(scan_unit, jobs):
            allf.extend(findings)
            if rc:
                failed.append((path, err))
    allf = annotate(sorted(set(allf)), {unit_rel(p): p for p, _ in units}, a.root)
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as o:
            for f in allf:
                o.write("\t".join(f) + "\n")
    counts = Counter((c, u, n, k) for c, u, n, k, _ in allf)
    # one IR finding per (function, kind) is what the ledger counts (the trap's source line moves with every edit of the file)
    if a.only:
        for f in allf:
            print("\t".join(f))
        print("audit_bounds: %d finding(s) in %d unit(s)" % (len(allf), len(units)))
        return 0
    ir_keys = {k: 1 for k in counts if k[0] in ("IR", "COPY")}
    for k in ir_keys:
        counts[k] = 1
    if a.write_ledger:
        with open(a.write_ledger, "w", encoding="utf-8", newline="\n") as o:
            for k in sorted(counts):
                o.write("\t".join(list(k) + [str(counts[k]), "TODO"]) + "\n")
        return 0
    ledger = load_ledger(a.ledger)
    major = clang_major(a.clang)
    found = [0] * len(ledger)
    new = []
    copy_rows = []
    for key in sorted(counts):
        c, u, n, k = key
        name, addr = split_name(n)
        i = next((i for i, r in enumerate(ledger) if r.matches(c, u, name, addr, k)), None)
        if i is None:
            new.append(key)
            continue
        found[i] += counts[key]
        if c == "COPY":
            copy_rows.append((key, ledger[i]))
        if c not in ("IR", "COPY") and counts[key] > ledger[i].count:
            new.append(key)
    stale = [r for i, r in enumerate(ledger) if major >= r.min_clang and (found[i] == 0 or (r.cls not in ("IR", "COPY") and found[i] < r.count))]
    print("audit_bounds: %d units (%d did not compile), %d findings in %d keys (WARN %d, IR %d, COPY %d); ledger %d rows; clang %d"
          % (len(units), len(failed), len(allf), len(counts), sum(1 for k in counts if k[0] == "WARN"), sum(1 for k in counts if k[0] == "IR"),
             sum(1 for k in counts if k[0] == "COPY"), len(ledger), major))
    for p, e in failed[:5]:
        print("  compile failed:", p, e.strip().replace("\n", " ")[:200])
    for r in stale:
        print("  stale ledger row (not found any more: the site was fixed, delete the row):", r.text())
    if new:
        print("audit_bounds: %d finding(s) NOT in config/bounds_ledger.tsv:" % len(new))
        detail = defaultdict(list)
        for c, u, n, k, d in allf:
            detail[(c, u, n, k)].append(d)
        for k in new:
            print("  %s\t%s\t%s\t%s\t(%s)" % (k[0], k[1], k[2], k[3], ", ".join(detail[k][:3])))
        print("  Read the access (the array's real size from retail's data layout, whether retail's code reads past it or a count bounds it; docs/p3/bug-classes.md class 24),")
        print("  fix the declaration in the decomp or add a mirror row, then record the finding in config/bounds_ledger.tsv with the reason.")
        if any(k[0] == "COPY" for k in new):
            print("  A COPY finding (a copy of a run-time length into a global): find what bounds the length (the file's size on the disc, a K_ASSERT, a count), put it in the row's reason and")
            print("  end the reason with `max=N`, the most bytes the copy writes: the audit then checks N against the object's room in the retail image (the distance to the next named symbol).")
        return 1
    detail = defaultdict(list)
    for c, u, n, k, d in allf:
        detail[(c, u, n, k)].append(d)
    bad = check_copies(copy_rows, detail, data_symbols(a.root))
    if bad:
        return 1
    if failed and not a.only:
        # a unit that does not compile in this mode is not a finding, but a build that compiled nothing must not pass
        if len(failed) > len(units) // 2:
            print("audit_bounds: most units did not compile: the target flags do not fit this build")
            return 1
    if a.strict and stale:
        return 1
    print("audit_bounds: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
