"""Persona 3 FES mirror passes that give the host compiler the prototypes the decomp keeps out of MWCC's sight (imported by tools/p3_mirror.py).

apply_port0_views        config/port0_views.tsv (the decomp's "view list", one row per unit and callee): where the decomp deliberately keeps a retail view of a
                         callee (no declaration, a K&R or by-value declaration the true type would change retail's bytes for), the host build needs the
                         true prototype, because x86 cdecl passes what the prototype says and nothing else.
                           include-owner-header   the unit includes the header that declares the callee (the mirror's copy of the header gets the prototype when
                                                  the header lacks it); a callee spelled FUN_/func_ while the header names it differently is `#define`d to
                                                  the header's name; a unit-local declaration of the old view is dropped
                           by-value wrapper       the unit passes a struct value where the callee takes a `const T *` (MWCC passes the address of a caller
                                                  temporary): `_Generic` wrappers take the struct by value and pass the address of their own copy; the unit's
                                                  block-scope views are dropped
                           call fix               one call is rewritten (a callee that takes more arguments than retail's caller sets)
forward_thunk_arguments  `void thunk(void) { callee(); }` (a retail tail call that forwards the argument registers) takes and forwards the parameters of a
                         callee that has a typed signature
forward_member_thunks    `RET thunk(T *x) { return callee(x->member); }` (retail `lw a0, off(a0); j callee`: the member replaces a0 and a1..a3 go on untouched)
                         takes and forwards three more integers, calling the callee through an unprototyped pointer (the libadxe wrappers of ADXSJD and the
                         ACS voice object's vtable methods: a start method lost its file name)
"""
import csv
import re
from pathlib import Path

CALL_FIX_RE = re.compile(r"replace `(?P<old>.+?)` by `(?P<new>.+?)` and include")
PROTO_RE = re.compile(r"^(?P<ret>.+?[\s\*])(?P<name>\w+)\s*\((?P<params>.*)\)\s*;\s*$")
VIEW_EXTERN_RE = re.compile(r"^extern\s+(?P<proto>.+?;)\s*(?:\(.*)?$")
INCLUDE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+[<"][^>"]+[>"][^\n]*\n', re.M)
FUNC_START_RE = re.compile(r"^\{|^[A-Za-z_][^;\n]*\)[ \t]*\{[ \t]*$", re.M)


def read_rows(tsv):
    with open(tsv, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def split_params(params):
    out, depth, cur = [], 0, ""
    for ch in params:
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def param_type(param):
    """The type part of `T name` (the name is the trailing identifier when something precedes it)."""
    m = re.match(r"^(?P<ty>.*?[\s\*])(?P<id>[A-Za-z_]\w*)(?P<arr>(?:\[[^\]]*\])*)$", param.strip())
    if m and m.group("ty").strip() not in ("", "const", "unsigned", "signed", "struct", "union", "enum"):
        return m.group("ty").strip() + m.group("arr")
    return param.strip()


def include_point(text):
    """Index after the last #include of the unit's leading block (before its first function body)."""
    m = FUNC_START_RE.search(text)
    limit = m.start() if m else len(text)
    end = None
    for inc in INCLUDE_RE.finditer(text, 0, limit):
        end = inc.end()
    if end is not None:
        return end
    # no include: after the leading comment
    pos = 0
    if text.lstrip().startswith("/*"):
        pos = text.index("*/") + 2
        pos = text.index("\n", pos) + 1 if "\n" in text[pos:] else len(text)
    return pos


def ensure_declared(mirror, header, name, prototype):
    """Append `extern <prototype>` to the mirror's copy of the owner header when the header does not declare `name`."""
    path = mirror / header
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    if re.search(r"\b" + re.escape(name) + r"\s*\(", text):
        return False
    decl = "extern " + prototype.strip() + "\n"
    tail = list(re.finditer(r"^[ \t]*#[ \t]*endif[^\n]*\n?", text, re.M))
    guarded = re.match(r"\s*(?:/\*.*?\*/\s*)*#\s*ifndef\s+\w+\s*\n\s*#\s*define", text, re.S) is not None
    if guarded and tail:
        at = tail[-1].start()
        text = text[:at] + decl + text[at:]
    else:
        text = text.rstrip("\n") + "\n" + decl
    path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
    return True


def wrapper_block(rows):
    """`_Generic` by-value wrappers for the by-value rows of one unit (the reference form of the decomp's a work branch)."""
    lines = ["/* port0 views (config/port0_views.tsv): a struct value passed where the callee takes a `const T *` goes through a wrapper that passes the",
             " * address of its own copy, which is what MWCC's aggregate ABI does with a caller temporary. */"]
    macros = []
    seen = set()
    for r in rows:
        tp = PROTO_RE.match(r["true_prototype"].strip())
        vm = VIEW_EXTERN_RE.match(r["retail_view"].strip())
        vp = PROTO_RE.match(vm.group("proto")) if vm else None
        if not tp or not vp or r["callee"] in seen:
            raise SystemExit(f"port0 views: cannot read the by-value row for {r['callee']}")
        seen.add(r["callee"])
        tparams, vparams = split_params(tp.group("params")), split_params(vp.group("params"))
        if len(tparams) != len(vparams):
            raise SystemExit(f"port0 views: {r['callee']}: the true and the retail view have different arities")
        ptr_idx = [i for i, (t, v) in enumerate(zip(tparams, vparams))
                   if param_type(t).endswith("*") and param_type(v).replace(" ", "") == re.sub(r"^const\s+", "", param_type(t)).rstrip("*").strip().replace(" ", "")]
        if len(ptr_idx) != 1:
            raise SystemExit(f"port0 views: {r['callee']}: no single pointer-to-value parameter")
        k = ptr_idx[0]
        value_type = param_type(vparams[k])
        names = [f"a{i}" for i in range(len(vparams))]
        decl = ", ".join(f"{param_type(v)} {n}" for v, n in zip(vparams, names))
        call = ", ".join(("&" + n) if i == k else n for i, n in enumerate(names))
        ret = tp.group("ret").strip()
        wrapper = f"p3View_{r['callee']}"
        lines.append(f"static inline {ret} {wrapper}({decl}) {{ return {r['callee']}({call}); }}")
        macros.append(f"#define {r['callee']}({', '.join(names)}) _Generic(({names[k]}), {value_type}: {wrapper}, default: {r['callee']})({', '.join(names)})")
    return "\n".join(lines + macros) + "\n"


def drop_block_externs(text, name):
    """Indented (block-scope) `extern ... name(...);` views."""
    return re.subn(r"^[ \t]+extern[^\n;]*\b" + re.escape(name) + r"\s*\([^;]*\);[ \t]*\r?\n", "", text, flags=re.M)


def apply_port0_views(mirror, tsv):
    mirror = Path(mirror)
    rows = read_rows(tsv)
    by_unit = {}
    for r in rows:
        by_unit.setdefault(r["unit"], []).append(r)
    stats = {"include": 0, "declared": 0, "alias": 0, "view": 0, "wrapper": 0, "fix": 0, "units": 0}
    for unit, urows in sorted(by_unit.items()):
        path = mirror / unit
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        orig = text
        headers, defines, byvalue, post = [], [], [], []
        for r in urows:
            hdr = r["owner_header"]
            if not (mirror / hdr).is_file():
                raise SystemExit(f"port0 views: {unit}: owner header {hdr} is not in the mirror")
            if hdr not in headers:
                headers.append(hdr)
            if ensure_declared(mirror, hdr, r["owner_name"], "".join(PROTO_RE.match(r["true_prototype"].strip()).group(0)) if PROTO_RE.match(r["true_prototype"].strip()) else r["true_prototype"]):
                stats["declared"] += 1
            kind = r["kind"]
            if r["owner_name"] != r["callee"] and kind == "include-owner-header":
                defines.append((r["callee"], r["owner_name"]))
            rv = r["retail_view"].strip()
            if kind == "include-owner-header":
                m = re.match(r"^\S+:\d+\s+(?P<decl>.+;)\s*$", rv)
                if m and m.group("decl") in text:
                    line = re.compile(r"^[ \t]*" + re.escape(m.group("decl")) + r"[ \t]*\r?\n", re.M)
                    text, n = line.subn("", text, count=1)
                    stats["view"] += n
            elif kind == "by-value wrapper":
                byvalue.append(r)
            elif kind == "call fix":
                m = CALL_FIX_RE.search(r["port_action"])
                if not m:
                    raise SystemExit(f"port0 views: {unit}: cannot read the call fix for {r['callee']}")
                if text.count(m.group("old")) != 1:
                    if m.group("new") not in text:
                        raise SystemExit(f"port0 views: {unit}: `{m.group('old')}` expected once")
                else:
                    text = text.replace(m.group("old"), m.group("new"))
                    stats["fix"] += 1
                m = re.match(r"^(?P<decl>\S[^()]*\(\);)", rv)
                if m:
                    line = re.compile(r"^[ \t]*" + re.escape(m.group("decl")) + r"[ \t]*\r?\n", re.M)
                    text, n = line.subn("", text, count=1)
                    stats["view"] += n
        for r in byvalue:
            text, n = drop_block_externs(text, r["callee"])
            stats["view"] += n
        block = ""
        for hdr in headers:
            rel = hdr[len("include/"):]
            if f'#include "{rel}"' not in text:
                block += f'#include "{rel}"\n'
                stats["include"] += 1
        for callee, owner in defines:
            if not re.search(r"^#define " + re.escape(callee) + r"\b", text, re.M):
                block += f"#define {callee} {owner}\n"
                stats["alias"] += 1
        if byvalue:
            block += wrapper_block(byvalue)
            stats["wrapper"] += len(byvalue)
        if block:
            at = include_point(text)
            text = text[:at] + block + text[at:]
        if text != orig:
            path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
            stats["units"] += 1
    return stats


# ---------------------------------------------------------------- tail-call thunks

THUNK_DEF_RE = re.compile(
    r"^(?P<ret>[A-Za-z_][\w \t\*]*?)(?P<sp>[ \t]+|[ \t]*\*+)(?P<name>\w+)\(void\)(?P<br>[ \t]*\r?\n?[ \t]*)\{[ \t]*(?P<ret2>return[ \t]+)?(?P<callee>\w+)\(\);[ \t]*\}", re.M)
TYPEISH = {"int", "long", "short", "char", "unsigned", "signed", "float", "double", "const", "void"}


def forward_thunk_arguments(mirror):
    """Returns (thunks changed, files changed)."""
    mirror = Path(mirror)
    changed_files, thunks = 0, 0
    for path in sorted((mirror / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if "(void)" not in text:
            continue
        edits = {}

        def sub(m):
            callee, name = m.group("callee"), m.group("name")
            pm = re.search(r"^(?:extern[ \t]+)?[A-Za-z_][\w \t\*]*?[ \t\*]" + re.escape(callee) + r"\((?P<params>[^;{}]*)\)[ \t]*[;{]", text, re.M)
            if pm is None:
                return m.group(0)
            params = split_params(pm.group("params"))
            if not params or params == ["void"] or any("(" in q or "..." in q for q in params):
                return m.group(0)
            names, decl = [], []
            for i, q in enumerate(params):
                nm = f"a{i}"
                mm = re.match(r"^(?P<ty>.*?[ \t\*])(?P<id>[A-Za-z_]\w*)(?P<arr>(?:\[[^\]]*\])*)$", q)
                if mm and mm.group("id") not in TYPEISH and mm.group("ty").strip() not in ("", "const", "unsigned", "signed", "struct", "union", "enum"):
                    decl.append(mm.group("ty") + nm + mm.group("arr"))
                else:
                    decl.append(q + " " + nm)
                names.append(nm)
            edits[name] = ", ".join(decl)
            return (f"{m.group('ret')}{m.group('sp')}{name}({', '.join(decl)}){m.group('br')}{{ "
                    f"{m.group('ret2') or ''}{callee}({', '.join(names)}); }}")

        new = THUNK_DEF_RE.sub(sub, text)
        if not edits:
            continue
        for name, decl in edits.items():
            new = re.sub(r"^((?:extern[ \t]+)?[A-Za-z_][\w \t\*]*?[ \t\*]" + re.escape(name) + r")\(void\)([ \t]*;)",
                         lambda mm: f"{mm.group(1)}({decl}){mm.group(2)}", new, flags=re.M)
        thunks += len(edits)
        path.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
        changed_files += 1
    return thunks, changed_files


# ---------------------------------------------------------------- member tail-call thunks

MEMBER_THUNK_RE = re.compile(
    r"^(?P<ret>(?:Sint32|Uint32|void|int|u32|s32|Sint16|Uint16|Sint8|Uint8))(?P<sp>[ \t]+)(?P<name>\w+)\((?P<ty>\w+)[ \t]+(?P<x>\w+)\)(?P<br>[ \t]*\r?\n)\{[ \t]*\r?\n"
    r"[ \t]*(?P<ret2>return[ \t]+)?(?P<callee>\w+)\((?P=x)->(?P<member>\w+)\);[ \t]*\r?\n\}", re.M)


def forward_member_thunks(mirror):
    """Returns (thunks changed, files changed). Retail's wrapper is `lw a0, off(a0); j callee`: it replaces a0 by the object's member and leaves a1..a3 as the
    caller set them, so the callee reads whatever its caller passed (the file name of ADXT_StartFname through an ACS voice's method). The decomp's C takes the
    object only. The thunk takes three more words and passes them on; the callee may take fewer (cdecl: the caller pops), so it is called through an
    unprototyped function pointer whatever its declaration says."""
    mirror = Path(mirror)
    changed_files, thunks = 0, 0
    headers = "\n".join(h.read_text(encoding="utf-8", errors="surrogateescape") for tree in ("include", "src") for h in sorted((mirror / tree).rglob("*.h")) if h.name != "mw_harvest_compat.h")
    for path in sorted((mirror / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if "->" not in text:
            continue
        count = 0

        def sub(m):
            nonlocal count
            ret = m.group("ret")
            # a wrapper that a header declares with its one parameter (the named ADXSJD getters) keeps it: every caller is typed by that prototype
            # (mw_harvest_compat.h's `void func_XXXX(int param_1);` drafts are not prototypes of the definitions: the unit does not include it)
            if re.search(r"\b" + re.escape(m.group("name")) + r"[ \t]*\([^;{}]*\)[ \t]*;", headers):
                return m.group(0)
            count += 1
            return (f"{ret}{m.group('sp')}{m.group('name')}({m.group('ty')} {m.group('x')}, int a1, int a2, int a3){m.group('br')}{{\n"
                    f"    {m.group('ret2') or ''}(({ret} (*)())(void *){m.group('callee')})({m.group('x')}->{m.group('member')}, a1, a2, a3);\n}}")

        new = MEMBER_THUNK_RE.sub(sub, text)
        if count:
            path.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
            thunks += count
            changed_files += 1
    return thunks, changed_files


# ---------------------------------------------------------------- pass-through thunks fed by the retail signatures

MARKER_RE = re.compile(r"^[ \t]*//[ \t]*FUN_(?P<addr>[0-9A-Fa-f]{8})\b[^\r\n]*\r?\n", re.M)
RETAIL_THUNK_RE = re.compile(
    r"[ \t]*(?P<ret>(?:[A-Za-z_]\w*[ \t\*]+)+?)(?P<name>\w+)\((?P<params>[^()]*)\)\s*\{\s*(?P<ret2>return[ \t]+)?(?P<callee>\w+)\((?P<args>[^;{}]*)\)\s*;\s*(?:return\s*;\s*)?\}")
FLOATISH = re.compile(r"\b(float|double|f32|f64|F32|F64)\b")


def read_thunk_rows(tsv):
    """address -> (arity, how a0 is formed, callee address): tools/p3/audit_thunks.py --rules (config/p3_thunk_arity.tsv)"""
    rows = {}
    for line in Path(tsv).read_text().splitlines():
        f = line.split("\t")
        if len(f) >= 4 and re.fullmatch(r"[0-9a-f]{8}", f[0]):
            rows[int(f[0], 16)] = (int(f[1]), f[2], int(f[3], 16))
    return rows


def forward_retail_thunks(mirror, rows_tsv):
    """Returns (thunks rewritten, files changed). A retail thunk (`[lw a0, off(a0)]; j callee`) leaves every argument register but a0 as its caller set it, so the callee reads
    what the caller passed. The decomp's definition takes the parameters Ghidra saw (`void f(void) { g(); }`): on i386 the arguments the thunk does not declare are not passed
    on and the callee reads stack garbage (the file name of row 79). `rows_tsv` holds, for each such thunk, the number of integer words the retail callee reads through it
    (tools/p3/audit_thunks.py, from tools/p3/data/retail_sigs.tsv and the thunk's instructions): the definition takes that many parameters (its own typed ones first) and calls
    the callee through an unprototyped pointer with all of them. The declarations of the name lose their parameter list (K&R, as the decomp keeps unit-local views)."""
    mirror = Path(mirror)
    rows = read_thunk_rows(rows_tsv)
    changed_files, done = 0, []
    for path in sorted((mirror / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if "FUN_" not in text:
            continue
        edits = []
        for mk in MARKER_RE.finditer(text):
            addr = int(mk.group("addr"), 16)
            row = rows.get(addr)
            if row is None:
                continue
            arity, a0, callee_addr = row
            dm = RETAIL_THUNK_RE.match(text, mk.end())
            if dm is None:
                continue
            params = dm.group("params").strip()
            old = [] if params in ("", "void") else split_params(params)
            if len(old) >= arity or any("(" in q or "..." in q or FLOATISH.search(q) for q in old):
                continue
            if FLOATISH.search(dm.group("ret")):
                continue
            names = []
            for q in old:
                mm = re.match(r"^.*?[ \t\*](?P<id>[A-Za-z_]\w*)(?:\[[^\]]*\])*$", q.strip())
                if mm is None:
                    names = None
                    break
                names.append(mm.group("id"))
            if names is None:
                continue
            callee_name = dm.group("callee")
            cm = re.match(r"^(?:FUN|func)_([0-9a-fA-F]{8})$", callee_name)
            if cm and int(cm.group(1), 16) != callee_addr:
                continue
            extra = [f"thunk_a{k}" for k in range(len(old), arity)]
            decl = old + [f"int {n}" for n in extra]
            old_args = split_params(dm.group("args")) if dm.group("args").strip() else []
            call_args = old_args + (names + extra)[len(old_args):]
            ret = dm.group("ret")
            new = (f"{ret}{dm.group('name')}({', '.join(decl)}) {{ {dm.group('ret2') or ''}(({ret.strip()} (*)())(void *){callee_name})({', '.join(call_args)}); }}")
            edits.append((dm.start(), dm.end(), new, dm.group("name"), ret))
        if not edits:
            continue
        for s, e, new, name, ret in sorted(edits, reverse=True):
            text = text[:s] + new + text[e:]
            done.append(name)
        path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
        changed_files += 1
    if done:
        # the declarations of the rewritten thunks (headers and the externs of other units) become unprototyped: every caller passes what the decomp's C passes
        pats = [(re.compile(r"^((?:extern[ \t]+)?[A-Za-z_][\w \t\*]*?[ \t\*]" + re.escape(n) + r")\([^()]*\)([ \t]*;)", re.M)) for n in done]
        for tree in ("src", "include"):
            for path in sorted((mirror / tree).rglob("*")):
                if path.suffix not in (".c", ".h"):
                    continue
                text = path.read_text(encoding="utf-8", errors="surrogateescape")
                new = text
                for pat in pats:
                    new = pat.sub(lambda mm: mm.group(1) + "()" + mm.group(2), new)
                if new != text:
                    path.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
    return len(done), changed_files
