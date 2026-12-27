#!/usr/bin/env python3
"""seam_abi for the RenderWare clean layer (docs/p3/RWCLEAN.md "The seam ABI guard"): the layer's definitions against every Orpheus-side view of them.

Izanagi's tools/port64/seam_abi.py compares a port native's definition with the prototypes the port declares for it. The clean layer moves the definitions of 133 retail
functions out of the P3 tree (the decomp's C, the carried overrides, the port's transcriptions are stripped or not spliced at the owned addresses, tools/gen_port.py), so what
reaches them is written against other signatures: a carried override declares the stream `s32` where the layer takes `void *` (0x004C1450, the P4 twin 0x003DEEA0 found the same
mismatch in Izanagi's tree), the decomp's m2c prototypes count the registers a function reads (`u64 f(u64 param_1)`), port sources declare what P4's library takes. On i386 and win32
every argument is one stack word, so only the argument COUNT and the RESULT kind (nothing, $v0, float) can differ; on x64 a pointer where the definition takes an integer, or the
reverse, is truncated (host pointer) or dereferenced (guest word) unless the rewriter adapts the call, which it does for the mirror (decomp, overrides) and the seam checker verifies for
port sources (tools/port64/seam_calls.py).

What this checks (a finding is reviewed in config/rwclean_seam_ledger.tsv: `<kind> <key> <reason>`, a row that matches nothing is stale):

  count    a prototype or call of an owned function (any spelling: func_<addr>, FUN_<addr>, the API names, the names the mirror stripped, an `__asm__("func_<addr>")` alias) passes fewer
           arguments than the layer's body reads (a parameter it ignores, `(void)offset;`, is not read). The missing one is a stack word on i386 and a register on x64: the layer
           reads whatever is in it.
  result   the layer returns a float and a view declares another class (the x87 stack leaks one slot per call on i386; x64 reads eax for an xmm0 result), or retail's callers read a
           result ($v0) that the layer's function does not return, or a port source reads a result the layer does not have.
  class    (x64) a parameter or the result is a pointer in the layer and an integer in the view or the reverse. A finding for the port's sources, which nothing adapts; only counted for
           the generated mirror, where the rewriter adapts every call to the ABI row (checked below).
  row      (x64, --abi) a spelling of an owned address whose row in the ABI table is not the layer's definition row (the mirror's calls are adapted to the row, so a wrong row is a wrong
           call everywhere); with --lib-abi the same for the P4 library's own spellings (`func_003e1220`): its units are compiled against the row of the library's definition, which
           for 18 owned functions was the matched C's guest-word view of what the layer defines with host pointers (tools/p3/rwclean_abi.py gives them the layer's row).
  norow    (x64) a spelling the compiled mirror calls or references that has no row (or an aggregate-parameter `skip` row): the call is not adapted at all.
  trap     a spelling of an owned function that config/call_traps.txt lists (an exe-level trap stub of that name exists) and that compiled text calls or references: the call reaches the
           stub, not the layer (RwFreeListForAllUsed: its `func_004c4200` forwarding reached the trap before the layer owned the address).
  stale    tools/p3/data/callee_arity.tsv and callee_float_ret.tsv (what the translator declares for a callee; generated from definitions that are no longer in the build) disagree with
           the layer (tools/p3/gen_callee_arity.py --update-owned corrects them).
  retail   the layer reads more integer arguments than retail's instructions read (tools/p3/data/retail_sigs.tsv): listed with --list, never a failure (a tail call undercounts).

    rwclean_seam_abi.py --izanagi <the pin's checkout> --mirror <build>/gen/decomp --bindings <build>/gen/p4rw/p4rw_bindings.tsv --stripped <build>/gen/stripped_functions.tsv
                        --port-sources FILE [--abi <build>/gen/obj64w/abi.json --lib-abi <build>/gen/p4rw/obj64w/abi_final.json] [--ledger FILE] [--stamp FILE] [--list] [--json FILE] [--strict]
    rwclean_seam_abi.py --selftest

The classes are the compile-free reading of tools/mipsdiff/sigs.py (pointer `*`, integer, float, void, 64-bit): on a definition the layer's own text is read, so a typedef'd function
pointer (RwcMallocFn) is a pointer. Exit 1 on a finding the ledger does not accept; --stamp skips the run when nothing it reads changed since it passed."""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "mipsdiff"))
import engine  # noqa: E402
import sigs  # noqa: E402

LEDGER = ROOT / "config" / "rwclean_seam_ledger.tsv"
FNS = ROOT / "config" / "rwclean" / "p3_fns.tsv"
MARKER = re.compile(r"^[ \t]*//[ \t]*FUN_(P3_)?([0-9A-Fa-f]{8})\b[ \t]*(.*)$", re.M)
SKIP_DIRS = {"third_party", "parked", "__pycache__"}
PORT_DIRS = (("include", "port"), ("src", "port"), ("engine/include", "port"), ("engine/src", "port"))
SOURCE_DIRS = (("overrides", "override"), ("decomp/include", "decomp"), ("decomp/src", "decomp"))   # without a generated mirror: the sources it is made from
KEYWORDS = {"if", "while", "for", "switch", "return", "sizeof", "else", "do", "case", "defined", "typedef"}


# ---------------------------------------------------------------------------------------------------------- C text helpers

def split_top(params):
    parts, depth, cur = [], 0, ""
    for ch in params:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts]


def ptr_typedefs(texts):
    out = set()
    for t in texts:
        for m in re.finditer(r"typedef\s+[^;{]*?\(\s*\*\s*(\w+)\s*\)\s*\(", t):
            out.add(m.group(1))
        for m in re.finditer(r"typedef\s+[\w \t]+\*\s*(\w+)\s*;", t):
            out.add(m.group(1))
    return out


def classify(decl, ptrs):
    """sigs.classify plus the layer's pointer typedefs (function pointer types are pointers)."""
    w = " ".join(decl.replace("const", " ").replace("volatile", " ").split()).split()
    if any(x in ptrs for x in w[:2]):
        return "p"
    return sigs.classify(decl)


def kind(c):
    """p pointer, i integer (any width), f float/double, v void, ? other"""
    return {"p": "p", "v": "v", "f": "f", "d": "f"}.get(c, "?" if c == "?" else "i")


def sig_of(ret_text, params_text, ptrs, star_in_ret=False):
    """(ret kind, [param kinds] or None for an unprototyped declaration, variadic)"""
    ret = "p" if star_in_ret else classify(re.sub(r"\b(extern|static|inline)\b", "", ret_text).strip(), ptrs)
    params = params_text.strip()
    if params == "":
        return kind(ret), None, False          # K&R: nothing is known about the parameters
    if params == "void":
        return kind(ret), [], False
    ps = split_top(params)
    va = ps[-1] == "..."
    if va:
        ps = ps[:-1]
    return kind(ret), [kind(classify(p, ptrs)) for p in ps], va


def call_args(text, i):
    """the top-level arguments of the call whose `(` is at text[i]: a list of strings, None when it does not close"""
    depth, cur, out, j, quote = 0, [], [], i, None
    n = len(text)
    while j < n:
        c = text[j]
        if quote:
            cur.append(c)
            if c == "\\":
                j += 1
                cur.append(text[j] if j < n else "")
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            cur.append(c)
        elif c in "([{":
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                s = "".join(cur).strip()
                if s or out:
                    out.append(s)
                return out
            cur.append(c)
        elif c == "," and depth == 1:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        j += 1
    return None


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------------------------------------------------- the layer

def body_of(text, m):
    """the text of the function body of the definition match m (comment-stripped text), '' when the braces do not close"""
    i = m.end() - 1
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
    return ""


def used_params(params_text, body):
    """how many leading parameters the body reads: the highest parameter whose name occurs in the body other than as `(void)name;` (a declared-and-ignored parameter, `_rwMemoryOpen(instance, offset, size)`)"""
    ps = split_top(params_text.strip()) if params_text.strip() not in ("", "void") else []
    names = []
    for p_ in ps:
        mm = re.search(r"(\w+)\s*(?:\[[^\]]*\])?\s*$", p_)
        names.append(mm.group(1) if mm and p_ != "..." else None)
    stripped = re.sub(r"\(\s*void\s*\)\s*\w+\s*;", "", body)
    last = 0
    for i, n in enumerate(names):
        if n and re.search(r"\b" + re.escape(n) + r"\b", stripped):
            last = i + 1
    return last


def read_fns(path=FNS):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        out[f[0].lower()] = f[1].lower()
    return out


def read_bindings(path):
    """(owned addresses, {address: exported symbol}) of the build's p4rw_bindings.tsv (`O <addr>` and `E <addr> <symbol>` rows)."""
    owned, exports = set(), {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) == 2 and f[0] == "O":
            owned.add(f[1].lower())
        elif len(f) == 3 and f[0] == "E":
            exports[f[1].lower()] = f[2]
    return owned, exports


def layer_defs(izanagi, fns, sources=None):
    """{p3 address: dict(name, ret, params, va, file, line, id)} for the layer's marked definitions that p3_fns.tsv binds (`sources`: the selected units' file names, default all)."""
    import gen_port
    src = Path(izanagi) / "src" / "rwclean"
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in sorted(src.glob("*.[ch]"))]
    ptrs = ptr_typedefs([sigs.strip_comments(t) for t in texts])
    out = {}
    for p in sorted(src.glob("*.c")):
        if sources and p.name not in sources:
            continue
        raw = p.read_text(encoding="utf-8", errors="surrogateescape")
        text = sigs.strip_comments(raw)
        defs = {}
        for m in sigs.DEF.finditer(text):
            if m.group(2) not in KEYWORDS:
                defs.setdefault(m.group(2), m)
        for mk in MARKER.finditer(raw):
            name = gen_port.marker_definition_name(raw, mk.end())
            ident = ("p3_" if mk[1] else "") + mk[2].lower()
            addr = fns.get(ident)
            if not name or not addr or name not in defs:
                continue
            m = defs[name]
            ret, params, va = sig_of(m.group(1), m.group(3), ptrs, "*" in m.group(0).split(name)[0])
            out[addr] = dict(name=name, ret=ret, params=params if params is not None else [], va=va, file=p.name, line=line_of(text, m.start()), id=ident,
                             reads=used_params(m.group(3), body_of(text, m)))
    return out, ptrs


def api_names(izanagi):
    """{p4 id: library API name} from the layer's facts (rw_inventory.tsv), when present: the spellings the P4 library's text and the carried overrides use."""
    out = {}
    p = Path(izanagi) / "src" / "rwclean" / "facts" / "rw_inventory.tsv"
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            f = line.split("\t")
            if len(f) > 3 and f[0] == "p4" and re.fullmatch(r"[0-9a-f]{8}", f[1]) and re.fullmatch(r"(?:Rw|Rt|Rp|_rw|_Rw)\w+", f[3]):
                out[f[1]] = f[3]
    return out


# ---------------------------------------------------------------------------------------------------------- the views

def decomp_names(root, owned):
    """{address: [names]}: the decomp's own definitions at the owned addresses (`// FUN_<addr>` then the definition), the names the mirror stripped."""
    import gen_port
    out = {}
    base = root / "decomp" / "src"
    for dp, _dn, fs in os.walk(base):
        for fn in fs:
            if not fn.endswith(".c"):
                continue
            raw = (Path(dp) / fn).read_text(encoding="utf-8", errors="replace")
            if "FUN_" not in raw:
                continue
            for mk in MARKER.finditer(raw):
                a = mk[2].lower()
                if a in owned:
                    n = gen_port.marker_definition_name(raw, mk.end())
                    if n:
                        out.setdefault(a, set()).add(n)
    return out


def walk_sources(root, mirror, port_sources):
    """(path, role) of every text that can call or declare an owned function: the port's include/, its compiled sources (`port_sources`: the files of the p3port and p3portee targets;
    without the list src/ minus the stale unbound src/rwclean), and the generated mirror (the decomp's units after the tables step stripped the owned definitions and spliced the
    overrides: what is compiled), else the sources it is made from."""
    dirs = list(PORT_DIRS)
    roots = [(root, d, r) for d, r in dirs]
    if mirror:
        roots += [(Path(mirror), "src", "mirror"), (Path(mirror), "include", "mirror")]
    else:
        roots += [(root, d, r) for d, r in SOURCE_DIRS]
    for base_root, sub, role in roots:
        base = base_root / sub
        for dp, dn, fs in os.walk(base):
            dn[:] = [d for d in dn if d not in SKIP_DIRS and not (role == "port" and sub == "src" and Path(dp) == base and d == "rwclean")]
            for fn in fs:
                if not fn.endswith((".c", ".h")):
                    continue
                if role == "port" and sub.endswith("src") and port_sources is not None and (Path(dp) / fn).resolve() not in port_sources:
                    continue
                yield Path(dp) / fn, role


def collect_views(root, mirror, port_sources, names_of, aliases, ptrs, owned_overrides):
    """Declarations/definitions and calls of every spelling of an owned function. names_of: {name: address}. Returns (decls, calls): lists of dicts."""
    alt = "|".join(sorted(map(re.escape, names_of), key=len, reverse=True))
    name_re = re.compile(r"\b(" + alt + r")\b[ \t]*\(")
    # `<ret> alias(params) __asm__("func_xxxxxxxx");` (the carried overrides' idiom: a private name bound to the retail symbol)
    asm_re = re.compile(r"(?m)^[ \t]*(?:extern[ \t]+)?([A-Za-z_][\w \t\*]*?)[ \t\r\n\*]+\b(\w+)[ \t]*\(([^;{}()]*(?:\([^()]*\)[^;{}()]*)*)\)[ \t\r\n]*__asm__[ \t]*\([ \t]*\"(func_[0-9a-fA-F]{8}|FUN_[0-9a-fA-F]{8})\"[ \t]*\)")
    decls, calls, bare = [], [], {}
    for path, role in walk_sources(root, mirror, port_sources):
        rel = path.relative_to(root).as_posix() if root in path.parents else "mirror/" + path.relative_to(mirror).as_posix()
        if role == "override":
            stem = path.stem
            if stem in owned_overrides:
                continue                 # an override at an owned address is not spliced: its own definition is not a view of the layer's
        raw = engine.read(path, root, errors="replace")
        if not (name_re.search(raw) or "__asm__" in raw):
            continue
        text = sigs.strip_comments(raw)
        local = dict(names_of)
        for m in re.finditer(r"(?<![\w\"])(" + alt + r")\b(?![ \t]*\(|\")", text):
            bare[(rel, m.group(1))] = bare.get((rel, m.group(1)), 0) + 1       # the name used as a value: a function pointer, an address
        for m in asm_re.finditer(text):
            tgt = m.group(4).lower().replace("fun_", "func_")
            a = tgt[len("func_"):]
            if a in aliases:
                local[m.group(2)] = a
                ret, params, va = sig_of(m.group(1), m.group(3), ptrs, "*" in m.group(0).split(m.group(2))[0])
                decls.append(dict(addr=a, name=m.group(2), file=rel, line=line_of(text, m.start()), role=role, ret=ret, params=params, va=va, label=True))
        for name in {n for n in local if n not in names_of}:
            for m in re.finditer(r"\b" + re.escape(name) + r"\b[ \t]*\(", text):
                pre = text[max(0, m.start() - 60):m.start()]
                if re.search(r"(?:^|[;{}\n])[ \t]*(?:extern[ \t]+)?[A-Za-z_][\w \t\*]*[ \t\*]$", pre) and not re.search(r"\b(return|else|case|goto|sizeof)[ \t]*$", pre):
                    continue                # a declaration (handled by asm_re)
                args = call_args(text, m.end() - 1)
                if args is not None:
                    calls.append(dict(addr=local[name], name=name, file=rel, line=line_of(text, m.start()), role=role, nargs=len(args), label=True))
        for m in name_re.finditer(text):
            name = m.group(1)
            addr = names_of[name]
            pre = text[max(0, m.start() - 80):m.start()]
            # a definition or declaration has a type before the name on the same logical line; a call has an operator, a bracket, `=`, `return`, or starts the statement
            line_start = text.rfind("\n", 0, m.start()) + 1
            before = text[line_start:m.start()]
            is_decl = bool(re.fullmatch(r"[ \t]*(?:extern[ \t]+|static[ \t]+|const[ \t]+|struct[ \t]+|unsigned[ \t]+)*[A-Za-z_][\w]*(?:[ \t]+[A-Za-z_]\w*)*[ \t\*]*", before)) and not re.match(r"[ \t]*(return|else|case|goto)\b", before)
            if is_decl:
                # the full parameter list, then `;` / `{` / K&R declarations
                close = m.end() - 1
                depth, j = 0, close
                while j < len(text):
                    if text[j] == "(":
                        depth += 1
                    elif text[j] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                params = text[close + 1:j]
                tail = text[j + 1:j + 40].lstrip()
                if not (tail.startswith((";", "{", "__asm__", "\n")) or tail[:1].isalpha() or tail == ""):
                    continue
                # return type text: the words before the name on this line (and the previous line when this one is only the name)
                ret_text = before
                if not before.strip():
                    prev_end = line_start - 1
                    prev_start = text.rfind("\n", 0, prev_end) + 1
                    ret_text = text[prev_start:prev_end]
                if tail.startswith("__asm__") or re.search(r"\b(typedef)\b", ret_text):
                    continue
                ret, ps, va = sig_of(ret_text, params, ptrs, "*" in before[-3:] or (not before.strip() and "*" in ret_text[-3:]))
                if ps is None and tail[:1].isalpha() and not tail.startswith("__asm__"):
                    # a K&R definition: the parameter declarations follow
                    knr = re.match(r"((?:[ \t]*[A-Za-z_][^;{}()]*;[ \t]*\n?)+)[ \t]*\{", text[j + 1:j + 2000])
                    if not knr:
                        continue
                decls.append(dict(addr=addr, name=name, file=rel, line=line_of(text, m.start()), role=role, ret=ret, params=ps, va=va, label=False,
                                  defn=tail.startswith("{") or tail[:1].isalpha()))
            else:
                args = call_args(text, m.end() - 1)
                if args is not None:
                    calls.append(dict(addr=addr, name=name, file=rel, line=line_of(text, m.start()), role=role, nargs=len(args)))
    return decls, calls, bare


# ---------------------------------------------------------------------------------------------------------- findings

def findings_for(layer, decls, calls, bare, data):
    out = []
    called = {(c["file"], c["name"]) for c in calls}
    called_names = {c["name"] for c in calls} | {n for (_f, n) in bare}
    cls_role = {"port": "port", "override": "mirror", "decomp": "mirror", "mirror": "mirror"}
    for a, L in sorted(layer.items()):
        lp, lret = L["params"], L["ret"]
        rd = lp if L["va"] else lp[:L["reads"]]          # the parameters the body reads: a declared-and-ignored one (`(void)offset;`) is no argument a caller must pass
        lint = sum(1 for k in rd if k != "f")
        lflt = sum(1 for k in rd if k == "f")
        for d in (x for x in decls if x["addr"] == a):
            # a declaration nobody calls (the decomp's extern lists, the vendor drafts that are not compiled) is no seam; a header's declaration counts when any file calls the name
            if d["file"].endswith(".h"):
                if d["name"] not in called_names:
                    continue
            elif (d["file"], d["name"]) not in called and (d["file"], d["name"]) not in bare and not d.get("defn"):
                continue
            where = f"{d['file']}:{d['line']}"
            key = f"{a}:{d['file']}:{d['name']}"
            role = cls_role[d["role"]]
            ps = d["params"]
            if ps is not None and not d["va"]:
                dint = sum(1 for k in ps if k != "f")
                dflt = sum(1 for k in ps if k == "f")
                if dint < lint or dflt < lflt:
                    out.append(("count", key, f"{where}: {d['name']} declares {dint} integer and {dflt} float parameters, {L['name']} ({L['file']}) reads {lint} and {lflt}", a, role))
                else:
                    for i, (kd, kl) in enumerate(zip([k for k in ps], lp)):
                        if (kd == "p") != (kl == "p") and "f" not in (kd, kl) and "?" not in (kd, kl):
                            out.append(("class", key + f":{i + 1}", f"{where}: {d['name']} parameter {i + 1} is `{kd}`, {L['name']} takes `{kl}`", a, role))
            if d["ret"] != lret and not (d["ret"] == "?" or lret == "?"):
                if "f" in (d["ret"], lret):
                    out.append(("result", key, f"{where}: {d['name']} returns `{d['ret']}`, {L['name']} returns `{lret}` (a float result is st(0) / xmm0, not eax)", a, role))
                elif (d["ret"] == "p") != (lret == "p") and "v" not in (d["ret"], lret):
                    out.append(("class", key + ":ret", f"{where}: {d['name']} returns `{d['ret']}`, {L['name']} returns `{lret}`", a, role))
                elif d["ret"] != "v" and lret == "v" and d["role"] == "port":
                    out.append(("result", key, f"{where}: {d['name']} reads a result, {L['name']} returns nothing", a, role))
        for c in (x for x in calls if x["addr"] == a):
            if c["nargs"] < lint + lflt and not L["va"]:
                # a call that passes fewer arguments than the layer reads (the unprototyped decomp declarations pass what retail's registers hold)
                out.append(("count", f"{a}:{c['file']}:{c['name']}:call", f"{c['file']}:{c['line']}: a call of {c['name']} passes {c['nargs']} arguments, {L['name']} reads {lint + lflt}", a, "mirror" if c["role"] != "port" else "port"))
        row = data["arity"].get(a)
        if row is not None and (len(row) != len(lp) or [("p" if ch == "p" else "f" if ch == "f" else "i") for ch in row] != ["p" if k == "p" else "f" if k == "f" else "i" for k in lp]):
            out.append(("stale", f"{a}:callee_arity", f"tools/p3/data/callee_arity.tsv has `{row}`, {L['name']} takes `{''.join('p' if k == 'p' else 'f' if k == 'f' else 'i' for k in lp)}`", a, "data"))
        if (a in data["float_ret"]) != (lret == "f"):
            out.append(("stale", f"{a}:callee_float_ret", f"tools/p3/data/callee_float_ret.tsv {'lists' if a in data['float_ret'] else 'does not list'} it, {L['name']} returns `{lret}`", a, "data"))
        r = data["retail"].get(a)
        if r and lint > int(r["ni"]) and int(r["ni"]) < 4 and not L["va"]:
            out.append(("retail", f"{a}:ni", f"{L['name']} reads {lint} integer arguments, retail's instructions read {r['ni']}", a, "data"))
        if r and lret == "v" and (int(r["rv"]) > 0):
            out.append(("result", f"{a}:retail-void", f"{L['name']} returns nothing, {r['rv']} retail callers read $v0", a, "retail"))
    return out


def read_data(root):
    data = {"arity": {}, "float_ret": set(), "retail": {}}
    d = root / "tools" / "p3" / "data"
    for line in (d / "callee_arity.tsv").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            f = line.split("\t")
            data["arity"][f[0]] = f[1]
    for line in (d / "callee_float_ret.tsv").read_text().splitlines():
        if re.fullmatch(r"[0-9a-f]{8}", line.strip()):
            data["float_ret"].add(line.strip())
    for line in (d / "retail_sigs.tsv").read_text().splitlines():
        if line.startswith(("#", "addr")):
            continue
        f = line.split("\t")
        data["retail"][f[0]] = dict(ni=f[2], nf=f[3], wide=f[5], ret=f[6], rv=f[7], rf=f[8])
    return data


def row_findings(layer, abi, names_by_addr, used):
    """x64: every spelling of an owned address has the layer's definition row in the ABI table, and every spelling the compiled text calls has a row at all (a call of a name
    with no row is not adapted: the 64-bit rewriter passes what the caller declared)."""
    out = []
    for (a, n, where) in sorted(used):
        row = abi.get(n)
        if row is None or row.get("skip"):
            out.append(("norow", f"{a}:{n}", f"{where}: {n} is called or referenced here and the ABI table has {'no row' if row is None else 'a skipped row (an aggregate parameter)'} for it: the call is not adapted to {layer[a]['name']}", a, "abi"))
    letter = {"ptr": "p", "int": "i", "float": "f", "other": "?", None: "v"}
    for a, L in sorted(layer.items()):
        want = ("".join("p" if k == "p" else "f" if k == "f" else "i" for k in L["params"]), "p" if L["ret"] == "p" else "f" if L["ret"] == "f" else "v" if L["ret"] == "v" else "i")
        for n in sorted(names_by_addr.get(a, ())):
            row = abi.get(n)
            if not row or row.get("skip"):
                continue
            got = ("".join(letter.get(p["cls"], "?") if p else "?" for p in row["params"]), letter.get(row["ret"], "?") if row["ret"] != "other" else "?")
            if row.get("va"):
                got = (got[0], got[1])
            same_params = got[0] == want[0] or (L["va"] and got[0] == want[0])
            ret_ok = got[1] == want[1] or "v" in (got[1], want[1]) or (got[1] in "i?" and want[1] in "i?")
            if not same_params or not ret_ok:
                out.append(("row", f"{a}:{n}", f"{n} has the row `{got[0]} -> {got[1]}`, {L['name']} ({L['file']}) defines `{want[0]} -> {want[1]}`", a, "abi"))
    return out


def read_ledger(path):
    rows = {}
    if Path(path).is_file():
        for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            f = line.split("\t", 2)
            if len(f) < 3:
                sys.exit(f"{path}:{n}: expected <kind>TAB<key>TAB<reason>")
            rows[(f[0], f[1])] = f[2]
    return rows


def digest(a, root):
    """what the verdict depends on: this tool, the ledger, the data tables, the pin, the build's bindings and ABI table, and the size and time of every text it scans"""
    h = hashlib.sha256()
    h.update(repr((a.sources, a.izanagi.replace("\\", "/"))).encode())
    files = [Path(__file__), Path(a.ledger), FNS, root / "config" / "rwclean_pin.txt", root / "tools" / "p3" / "data" / "callee_arity.tsv", root / "tools" / "p3" / "data" / "callee_float_ret.tsv",
             root / "tools" / "p3" / "data" / "retail_sigs.tsv", root / "config" / "call_traps.txt"]
    files += [Path(x) for x in (a.abi, a.bindings, a.stripped, a.port_sources) if x]
    dirs = [*engine.include_roots(root), *engine.source_roots(root)] + ([Path(a.mirror) / "src", Path(a.mirror) / "include"] if a.mirror else [root / "overrides", root / "decomp" / "src", root / "decomp" / "include"])
    for d in dirs:
        for dp, dn, fs in os.walk(d):
            dn.sort()
            files += [Path(dp) / f for f in sorted(fs) if f.endswith((".c", ".h"))]
    for f in files:
        try:
            st = f.stat()
            h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
        except OSError:
            h.update(f"{f}:missing".encode())
    return h.hexdigest()


def selftest():
    """Each kind of finding on a synthetic tree (a one-function layer, a mirror and a port with one wrong view each): the guard must name every one and nothing else."""
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "iz" / "src" / "rwclean").mkdir(parents=True)
        (td / "root" / "config" / "rwclean").mkdir(parents=True)
        for sub in ("include", "src", "overrides", "decomp/src", "decomp/include", "tools/p3/data"):
            (td / "root" / sub).mkdir(parents=True)
        (td / "mirror" / "src").mkdir(parents=True)
        (td / "mirror" / "include").mkdir(parents=True)
        (td / "iz" / "src" / "rwclean" / "rwc_x.c").write_text(
            "typedef int RwInt32;\ntypedef float RwReal;\n// FUN_00001000\nRwInt32 StreamRead(void *stream, void *buf, RwInt32 size)\n{\n    return size + (stream != buf);\n}\n"
            "// FUN_00002000\nRwReal Length(const float *v)\n{\n    return v[0];\n}\n// FUN_00003000\nvoid *Skip(void *stream, RwInt32 n, RwInt32 unused)\n{\n    (void)unused;\n    return stream + n;\n}\n")
        (td / "root" / "config" / "rwclean" / "p3_fns.tsv").write_text("# t\n00001000\t00401000\tbound\tm\th\t\n00002000\t00402000\tbound\tm\th\t\n00003000\t00403000\tbound\tm\th\t\n")
        (td / "bindings.tsv").write_text("O\t00401000\nO\t00402000\nO\t00403000\nE\t00401000\tp4rw_StreamRead\nE\t00402000\tp4rw_Length\nE\t00403000\tp4rw_Skip\n")
        (td / "root" / "tools" / "p3" / "data" / "callee_arity.tsv").write_text("00401000\tipp\n")
        (td / "root" / "tools" / "p3" / "data" / "callee_float_ret.tsv").write_text("")
        (td / "root" / "tools" / "p3" / "data" / "retail_sigs.tsv").write_text("addr\tsize\tni\tnf\tptr\twide\tret\trv\trf\n")
        (td / "root" / "config" / "rwclean_pin.txt").write_text("commit 0\n")
        # the mirror: a call that drops the size, a float result declared void and read as an int, an integer where the port takes... (the port below)
        (td / "mirror" / "src" / "a.c").write_text(
            "extern int func_00401000(void *, void *);\nextern void func_00402000(float *);\nextern int FUN_00403000(int, int);\n"
            "void f(void *s, void *b, float *v)\n{\n    func_00401000(s, b);\n    func_00402000(v);\n    FUN_00403000(0, 4);\n    Skip(s, 1);\n}\n")
        (td / "root" / "config" / "call_traps.txt").write_text("# traps\nSkip\n")
        (td / "root" / "src" / "port.c").write_text("extern int func_00401000(int stream, void *buf, int size);\nint g(int s, void *b)\n{\n    return func_00401000(s, b, 4);\n}\n")
        (td / "abi.json").write_text(json.dumps({
            "func_00401000": {"params": [{"cls": "int", "ct": "int", "fn": False}, {"cls": "ptr", "ct": "void *", "fn": False}, {"cls": "int", "ct": "int", "fn": False}], "ret": "int", "rt": "int", "skip": False},
            "func_00402000": {"params": [{"cls": "ptr", "ct": "float *", "fn": False}], "ret": "float", "rt": "float", "skip": False},
            "func_00403000": {"params": [{"cls": "ptr", "ct": "void *", "fn": False}, {"cls": "int", "ct": "int", "fn": False}], "ret": "ptr", "rt": "void *", "skip": False}}))
        (td / "lib_abi.json").write_text(json.dumps({"func_00001000": {"params": [{"cls": "int", "ct": "int"}, {"cls": "ptr", "ct": "void *", "fn": False}, {"cls": "int", "ct": "int"}], "ret": "int", "rt": "int", "skip": False}}))
        (td / "ledger.tsv").write_text("")
        cmd = [sys.executable, str(Path(__file__)), "--root", str(td / "root"), "--izanagi", str(td / "iz"), "--mirror", str(td / "mirror"), "--bindings", str(td / "bindings.tsv"),
               "--abi", str(td / "abi.json"), "--lib-abi", str(td / "lib_abi.json"), "--ledger", str(td / "ledger.tsv"), "--list"]
        p = subprocess.run(cmd, capture_output=True, text=True)
        out = p.stdout
        want = [("count", "a call of func_00401000 passes 2 arguments"), ("result", "func_00402000 returns `v`, Length returns `f`"), ("class", "func_00401000 parameter 1 is `i`, StreamRead takes `p`"),
                ("stale", "callee_arity.tsv has `ipp`, StreamRead takes `ppi`"), ("row", "func_00401000 has the row `ipi -> i`, StreamRead"), ("count", "a call of FUN_00403000 passes 2 arguments"),
                ("row", "func_00001000 (the library's spelling) has the row `ipi -> i`"), ("trap", "Skip is a call trap name")]
        # Skip(stream, n, unused): FUN_00403000(int, int) passes the two parameters the body reads: no count finding, but the integer for the pointer is a class finding of the mirror
        bad = [w for w in want[:5] + want[6:] if not any(f"rwclean_seam_abi: {k} " in ln and frag in ln for ln in out.splitlines() for k, frag in [w])]
        if any(f"a call of FUN_00403000" in ln and "rwclean_seam_abi: count" in ln for ln in out.splitlines()):
            bad.append(want[5])
        if bad or p.returncode != 1:
            print(out)
            print(p.stderr)
            sys.exit(f"rwclean_seam_abi --selftest: FAILED (missing {bad}, rc {p.returncode})")
        print("rwclean_seam_abi --selftest: count, result, class, stale, row, library-row and trap findings found; the unused parameter is not a count finding")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--izanagi", default="", help="the Izanagi checkout at config/rwclean_pin.txt (src/rwclean)")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--abi", default="", help="gen/obj64w/abi.json (x64): also check the ABI rows")
    ap.add_argument("--lib-abi", default="", help="<build>/gen/p4rw/obj64w/abi_final.json (x64): the table the P4 library's units are compiled against; its spellings of an owned function must have the layer's row")
    ap.add_argument("--mirror", default="", help="the generated mirror (<build>/gen/decomp): what the build compiles; without it the decomp and override sources")
    ap.add_argument("--bindings", default="", help="<build>/gen/p4rw/p4rw_bindings.tsv: the owned addresses of this configuration (`O` rows)")
    ap.add_argument("--stripped", default="", help="<build>/gen/stripped_functions.tsv: the names the mirror stripped at the owned addresses")
    ap.add_argument("--sources", default="", help="comma list: the layer's selected source files (rwc_matrix.c,...); default all")
    ap.add_argument("--port-sources", default="", help="file: the port's compiled .c sources, one per line (the p3port and p3portee targets); default every src/ file but src/rwclean")
    ap.add_argument("--ledger", default=str(LEDGER))
    ap.add_argument("--list", action="store_true", help="print every finding, accepted ones too")
    ap.add_argument("--strict", action="store_true", help="a ledger row that matches nothing fails")
    ap.add_argument("--json", default="", help="write the findings and the per-address views")
    ap.add_argument("--stamp", default="", help="a file: the run is skipped when nothing it reads changed since it passed (the stamp holds the digest)")
    ap.add_argument("--selftest", action="store_true", help="run the guard on a synthetic tree with one finding of each kind")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.izanagi:
        ap.error("--izanagi is required")
    root = Path(a.root)
    stamp = Path(a.stamp) if a.stamp else None
    dig = digest(a, root) if stamp else ""
    if stamp and stamp.is_file() and stamp.read_text().strip() == dig:
        print("rwclean_seam_abi: nothing changed since the last pass")
        stamp.write_text(dig + "\n")        # (touched: the build's output is newer than its inputs again)
        return
    fns = read_fns(root / "config" / "rwclean" / "p3_fns.tsv")
    sources = {Path(s).name for s in a.sources.split(",") if s}
    layer, ptrs = layer_defs(a.izanagi, fns, sources)
    exports = {}
    if a.bindings:
        owned_b, exports = read_bindings(a.bindings)
        layer = {k: v for k, v in layer.items() if k in owned_b}
        missing = sorted(owned_b - set(layer))
        if missing:
            print("rwclean_seam_abi: owned addresses the layer's sources have no marked definition for: " + ", ".join(missing[:8]))
    owned = set(layer)
    api = api_names(a.izanagi)
    names_of, aliases = {}, set(owned)
    p3_of_p4 = {p4: p3 for p4, p3 in fns.items()}
    for addr, L in layer.items():
        names_of[L["name"]] = addr
        for sp in ("func_%s", "FUN_%s"):
            names_of[sp % addr] = addr
            names_of[sp % addr.upper()] = addr
    for p4, p3 in p3_of_p4.items():
        if p4 in api and p3 in owned:
            names_of[api[p4]] = p3
    for addr, ns in decomp_names(root, owned).items():
        for n in ns:
            names_of[n] = addr
    if a.stripped and Path(a.stripped).is_file():
        for line in Path(a.stripped).read_text(encoding="utf-8").splitlines():
            f = line.split("\t")
            if len(f) == 2 and f[0].lower() in owned and re.fullmatch(r"[A-Za-z_]\w+", f[1]):
                names_of[f[1]] = f[0].lower()
    for addr, sym in exports.items():
        if addr in owned and sym.startswith("p4rw_"):
            names_of.setdefault(sym[len("p4rw_"):], addr)
    owned_ovr = {a_ for a_ in owned if (root / "overrides" / (a_ + ".c")).is_file()}
    port_sources = None
    if a.port_sources:
        port_sources = set()
        for line in Path(a.port_sources).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                port_sources.add((Path(line) if Path(line).is_absolute() else root / line).resolve())
    decls, calls, bare = collect_views(root, Path(a.mirror) if a.mirror else None, port_sources, names_of, aliases, ptrs, owned_ovr)
    data = read_data(root)
    found = findings_for(layer, decls, calls, bare, data)
    if a.abi:
        abi = json.loads(Path(a.abi).read_text(encoding="utf-8"))
        names_by_addr = {}
        for n, ad in names_of.items():
            names_by_addr.setdefault(ad, set()).add(n)
        # an `__asm__("func_xxxxxxxx")` alias is called through its label's row (tools/port64/gptr_rewrite.py linked_name)
        used = {(c["addr"], "func_" + c["addr"] if c.get("label") else c["name"], f"{c['file']}:{c['line']}") for c in calls}
        for d in decls:
            names_by_addr.setdefault(d["addr"], set()).add("func_" + d["addr"] if d.get("label") else d["name"])
        found += row_findings(layer, abi, names_by_addr, used)
    if a.lib_abi:
        # the library calls an owned function by its own spelling (func_003e1220 for RwFreeListCreateAndPreallocateSpace), tools/p3/p4rw_bind.py makes that name the layer's function and
        # the library's units are compiled against the row the table has for the spelling: it must be the layer's (tools/p3/rwclean_abi.py gives it)
        libabi = json.loads(Path(a.lib_abi).read_text(encoding="utf-8"))
        p4_of = {p3: p4 for p4, p3 in fns.items() if not p4.startswith("p3_")}
        lib_names = {ad: {"func_" + p4, "FUN_" + p4.upper(), "FUN_" + p4} for ad, p4 in p4_of.items() if ad in layer}
        found += [("row", "lib:" + f[1], f[2].replace(" has the row", " (the library's spelling) has the row"), f[3], "abi") for f in row_findings(layer, libabi, lib_names, set())]
    traps = set()
    tp = root / "config" / "call_traps.txt"
    if tp.is_file():
        traps = {ln.split()[0] for ln in tp.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")}
    for c in calls:
        if c["name"] in traps and not c.get("label"):
            found.append(("trap", f"{c['addr']}:{c['name']}", f"{c['file']}:{c['line']}: {c['name']} is a call trap name (config/call_traps.txt) and a call of it reaches the trap stub, not {layer[c['addr']]['name']}", c["addr"], "trap"))
    for (f_, n_), _count in bare.items():
        if n_ in traps and n_ in names_of:
            found.append(("trap", f"{names_of[n_]}:{n_}:ref", f"{f_}: {n_} is a call trap name (config/call_traps.txt) and is referenced here", names_of[n_], "trap"))
    ledger = read_ledger(a.ledger)
    new = [f for f in found if (f[0], f[1]) not in ledger]
    stale = [k for k in ledger if k not in {(f[0], f[1]) for f in found}]
    # the build-time gate: i386 and win32 hazards (count, result, stale facts) and x64's (class for port sources, rows) fail; the class of mirror views is the rewriter's job and is only counted
    gate = [f for f in new if not (f[0] == "class" and f[4] == "mirror") and f[0] != "retail"]
    if a.json:
        Path(a.json).write_text(json.dumps(dict(layer=layer, decls=decls, calls=calls, findings=found), indent=1), encoding="utf-8")
    shown = found if a.list else gate
    for kind_, key, why, _addr, role in shown:
        mark = "" if (kind_, key) in ledger else " [NEW]"
        print(f"rwclean_seam_abi: {kind_} {key}: {why}{mark}")
    if stale:
        print(f"rwclean_seam_abi: {len(stale)} ledger rows match nothing (remove them): " + ", ".join("%s %s" % k for k in sorted(stale)[:4]))
    counts = {}
    for f in found:
        counts[(f[0], f[4])] = counts.get((f[0], f[4]), 0) + 1
    print(f"rwclean_seam_abi: {len(layer)} owned functions, {len(decls)} declarations and {len(calls)} calls of their spellings; {len(found)} findings "
          f"({', '.join('%s/%s %d' % (k[0], k[1], v) for k, v in sorted(counts.items())) or 'none'}), {len(found) - len(new)} accepted by the ledger, {len(gate)} to fix")
    if gate or (a.strict and stale):
        sys.exit(1)
    if stamp:
        stamp.write_text(dig + "\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
