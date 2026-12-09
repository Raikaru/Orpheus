#!/usr/bin/env python3
"""Facts about every function, call and function-pointer use of the port, from clang's AST of the generated mirror (the input of tools/p3/audit_*.py).

The decomp is Ghidra output tidied by hand and was written for MIPS, where integer and float arguments take separate register files, a `void` function leaves a result
in $v0 anyway, a call without arguments leaves the caller's registers in place and a `u64` is one register. On the i386 host all of that is stack layout. The audits compare
the *declared* shapes (this tool) with the shapes the retail code uses (tools/p3/retail_sigs.py). This tool needs clang's Python bindings and libclang:

    pip install clang==19.1.7        (or put its `clang/` directory on PYTHONPATH)
    python tools/p3/abi_facts.py --build <build dir> [--out <build dir>/abi] [-j 3] [--unit <path part>]

It reads <build dir>/compile_commands.json, parses each translation unit of the mirror (`gen/decomp/src`) and of the port (`src/`, `overrides/` carried into the mirror) with the
unit's own flags plus a few extra warnings, and writes one JSON file per unit (`<out>/<n>.json`):

    fns    [{name, file, line, def, static, ret, params, proto, variadic, addr}]   kinds: i (<=32-bit integer, pointer, enum), q (64-bit integer), f, d, v, sN (struct by value, N bytes)
    calls  [{in, line, callee, indirect, ncallee, args, res, used}]                  args: [kind, source kind] after implicit conversion (a float promoted to double through a
                                                                                    function without a prototype shows as ["d", "f"]); res: the callee's result kind; used: 1/0/-1
    vars   [{name, file, line, static, const, init, type}]                          file-scope variables
    diags  [{file, line, flag, text}]                                               -Wincompatible-function-pointer-types, the -Wuninitialized family, -Wreturn-mismatch
    ptrs   [{file, line, name, params, ret}]                                         function-pointer typedefs and fields (their shape)
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import sys
from multiprocessing import Pool
from pathlib import Path

EXTRA = ["-Wincompatible-function-pointer-types", "-Wuninitialized", "-Wsometimes-uninitialized", "-Wconditional-uninitialized", "-Wreturn-mismatch",
         "-Wint-conversion", "-Wno-error"]
DIAG_FLAGS = ("incompatible-function-pointer-types", "uninitialized", "sometimes-uninitialized", "conditional-uninitialized", "return-mismatch", "int-conversion")
ADDR_NAME = re.compile(r"^(?:FUN|func)_([0-9a-fA-F]{8})$")
MARKER = re.compile(r"^\s*//\s*FUN_([0-9A-Fa-f]{8})\b")


_CI = None


def load_clang():
    global _CI
    if _CI is not None:
        return _CI
    for p in os.environ.get("ABI_CLANG_PY", "").split(os.pathsep):
        if p:
            sys.path.insert(0, p)
    sys.path.insert(0, str(Path.home() / "orp-sweep" / "pylib"))
    import clang.cindex as ci
    lib = os.environ.get("LIBCLANG", "")
    for cand in [lib, "/usr/lib/llvm-19/lib/libclang-19.so.1", "/usr/lib/llvm-19/lib/libclang.so.1", "/usr/lib/x86_64-linux-gnu/libclang-19.so.1"]:
        if cand and Path(cand).exists():
            ci.Config.set_library_file(cand)
            break
    _CI = ci
    return ci


def kind_of(ci, t):
    c = t.get_canonical()
    k = c.kind
    TK = ci.TypeKind
    if k == TK.VOID:
        return "v"
    if k == TK.FLOAT:
        return "f"
    if k in (TK.DOUBLE, TK.LONGDOUBLE):
        return "d"
    if k in (TK.RECORD, TK.CONSTANTARRAY, TK.INCOMPLETEARRAY):
        return "s%d" % max(c.get_size(), 0) if k == TK.RECORD else "p"
    if k == TK.POINTER or k == TK.BLOCKPOINTER:
        return "i"
    try:
        sz = c.get_size()
    except Exception:
        sz = 4
    if k in (TK.LONGLONG, TK.ULONGLONG, TK.INT128, TK.UINT128) or sz == 8:
        return "q"
    return "i"


def fn_shape(ci, ft):
    """(ret kind, [param kinds], has prototype, variadic) of a function type"""
    TK = ci.TypeKind
    c = ft.get_canonical()
    if c.kind == TK.POINTER:
        c = c.get_pointee().get_canonical()
    if c.kind not in (TK.FUNCTIONPROTO, TK.FUNCTIONNOPROTO):
        return None
    ret = kind_of(ci, c.get_result())
    try:
        rw = c.get_result().get_canonical().get_size()
    except Exception:
        rw = 4
    if c.kind == TK.FUNCTIONNOPROTO:
        return ret, [], False, False, rw
    return ret, [kind_of(ci, a) for a in c.argument_types()], True, c.is_function_variadic(), rw


class Unit:
    def __init__(self, ci, path, args):
        self.ci = ci
        self.path = path
        self.index = ci.Index.create()
        self.tu = self.index.parse(path, args=args)
        self.fns, self.calls, self.vars, self.diags, self.ptrs = [], [], [], [], []
        self.inits = []
        self.written = {}
        self.cur_addr, self.cur_used, self.cur_passed, self.cur_vrefs = None, {}, {}, {}
        self._lines = {}
        self._seen_decl = set()

    def lines(self, f):
        if f not in self._lines:
            try:
                self._lines[f] = Path(f).read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError:
                self._lines[f] = []
        return self._lines[f]

    def marker_before(self, f, line):
        L = self.lines(f)
        j = line - 2
        for _ in range(8):
            if j < 0 or j >= len(L):
                break
            m = MARKER.match(L[j])
            if m:
                return m.group(1).lower()
            s = L[j].strip()
            if s and not s.startswith(("#pragma", "//", "/*", "*", "#if", "#else", "#endif", "#define", "#include")) and not s.endswith("*/"):
                break
            j -= 1
        return None

    def loc(self, c):
        l = c.location
        return (l.file.name if l.file else "", l.line)

    def run(self):
        ci = self.ci
        CK = ci.CursorKind
        main = self.path
        for d in self.tu.diagnostics:
            opt = d.option or ""
            if any(opt.endswith(f) for f in DIAG_FLAGS):
                f = d.location.file.name if d.location.file else ""
                rec = {"file": f, "line": d.location.line, "flag": opt, "text": d.spelling[:400]}
                if "uninitialized" in opt:
                    # the note "variable 'x' is declared here" names the declaration, and its type decides how to initialise it
                    nm = re.search(r"variable '(\w+)'", d.spelling)
                    for ch in d.children:
                        if ("declared here" in ch.spelling or "initialize the variable" in ch.spelling) and ch.location.file:
                            rec["decl"] = [ch.location.file.name, ch.location.line, ch.location.column]
                            rec["dinsert"] = "initialize" in ch.spelling     # the note points at where an initialiser goes (after the declarator), else at the name
                            rec["dname"] = nm.group(1) if nm else None
                            try:
                                cur = ci.Cursor.from_location(self.tu, ch.location)
                                cands = [cur] + list(cur.get_children()) if cur.kind != ci.CursorKind.VAR_DECL else [cur]
                                for c in cands:
                                    if c.kind == ci.CursorKind.VAR_DECL and (not nm or c.spelling == nm.group(1)):
                                        k = c.type.get_canonical().kind
                                        rec["dkind"] = "agg" if k in (ci.TypeKind.RECORD, ci.TypeKind.CONSTANTARRAY) else "scalar"
                                        rec["dstatic"] = c.storage_class == ci.StorageClass.STATIC
                                        break
                            except Exception:
                                pass
                            break
                self.diags.append(rec)
        for c in self.tu.cursor.get_children():
            f, line = self.loc(c)
            inmain = f == main
            k = c.kind
            if k == CK.FUNCTION_DECL:
                self.fn(c, f, line)
                if inmain and c.is_definition():
                    self.walk_body(c, c.spelling)
            elif k == CK.VAR_DECL:
                self.var(c, f, line)
                if inmain:
                    self.walk_expr_children(c, c.spelling)
                    self.var_inits(c)
            elif k == CK.TYPEDEF_DECL:
                self.typedef_ptr(c, f, line)
            elif k in (CK.STRUCT_DECL, CK.UNION_DECL):
                if f.startswith("/usr/"):
                    continue
                for fc in c.get_children():
                    if fc.kind == CK.FIELD_DECL:
                        sh = fn_shape(ci, fc.type)
                        if sh and fc.type.get_canonical().kind == ci.TypeKind.POINTER:
                            key = ("fld", f, fc.location.line, fc.spelling)
                            if key not in self._seen_decl:
                                self._seen_decl.add(key)
                                self.ptrs.append({"file": f, "line": fc.location.line, "name": (c.spelling or "") + "." + fc.spelling, "ret": sh[0], "params": sh[1], "proto": sh[2]})

    def struct_key(self, t):
        t = t.get_canonical()
        while t.kind in (self.ci.TypeKind.CONSTANTARRAY, self.ci.TypeKind.INCOMPLETEARRAY):
            t = t.element_type.get_canonical()
        return t.spelling

    def fn_ref(self, c, depth=0):
        """the function a (cast, parenthesised, address-of) expression names, else None"""
        CK = self.ci.CursorKind
        if c.kind == CK.DECL_REF_EXPR:
            r = c.referenced
            return r.spelling if r is not None and r.kind == CK.FUNCTION_DECL else None
        if depth > 6 or c.kind in (CK.INIT_LIST_EXPR, CK.CALL_EXPR, CK.STRING_LITERAL):
            return None
        for ch in c.get_children():
            r = self.fn_ref(ch, depth + 1)
            if r:
                return r
        return None

    def init_walk(self, c, path, var, stype):
        CK = self.ci.CursorKind
        idx = 0
        for ch in c.get_children():
            if ch.kind in (CK.TYPE_REF, CK.NAMESPACE_REF):
                continue
            if ch.kind == CK.INIT_LIST_EXPR:
                self.init_walk(ch, path + [idx], var, stype)
            else:
                r = self.fn_ref(ch)
                if r:
                    self.inits.append({"var": var, "stype": stype, "path": path + [idx], "fn": r})
            idx += 1

    def var_inits(self, c):
        CK = self.ci.CursorKind
        for ch in c.get_children():
            if ch.kind == CK.INIT_LIST_EXPR:
                self.init_walk(ch, [], c.spelling, self.struct_key(c.type))
            elif ch.kind not in (CK.TYPE_REF, CK.NAMESPACE_REF, CK.PARM_DECL):
                r = self.fn_ref(ch)
                if r:
                    self.inits.append({"var": c.spelling, "stype": self.struct_key(c.type), "path": [0], "fn": r})

    def typedef_ptr(self, c, f, line):
        ci = self.ci
        t = c.underlying_typedef_type
        sh = fn_shape(ci, t)
        if sh and not f.startswith("/usr/"):
            key = ("td", f, line, c.spelling)
            if key not in self._seen_decl:
                self._seen_decl.add(key)
                self.ptrs.append({"file": f, "line": line, "name": c.spelling, "ret": sh[0], "params": sh[1], "proto": sh[2]})

    def fn(self, c, f, line):
        if f.startswith("/usr/"):
            return
        ci = self.ci
        sh = fn_shape(ci, c.type)
        if sh is None:
            return
        isdef = c.is_definition()
        key = (c.spelling, f, line, isdef)
        if key in self._seen_decl:
            return
        self._seen_decl.add(key)
        m = ADDR_NAME.match(c.spelling)
        addr = m.group(1).lower() if m else None
        if isdef and f.endswith(".c"):
            mk = self.marker_before(f, line)
            if mk:
                addr = mk if not addr else addr
        if addr is None and not isdef:
            # a prototype: the marker never precedes it
            pass
        # parameter names and the kind of each declared parameter
        names = [a.spelling for a in c.get_arguments()]
        self.fns.append({"name": c.spelling, "file": f, "line": line, "def": bool(isdef), "static": c.storage_class == ci.StorageClass.STATIC,
                         "ret": sh[0], "retw": sh[4], "params": sh[1], "proto": sh[2], "variadic": sh[3], "addr": addr, "pnames": names,
                         "marker": self.marker_before(f, line) if isdef else None})

    def var(self, c, f, line):
        if f.startswith("/usr/"):
            return
        ci = self.ci
        key = ("v", c.spelling, f, line)
        if key in self._seen_decl:
            return
        self._seen_decl.add(key)
        t = c.type
        has_init = any(ch.kind not in (ci.CursorKind.TYPE_REF, ci.CursorKind.NAMESPACE_REF, ci.CursorKind.PARM_DECL) for ch in c.get_children())
        self.vars.append({"name": c.spelling, "file": f, "line": line, "static": c.storage_class == ci.StorageClass.STATIC,
                          "extern": c.storage_class == ci.StorageClass.EXTERN, "const": t.is_const_qualified(),
                          "init": bool(has_init and c.is_definition()), "def": bool(c.is_definition()), "size": t.get_size() if t.get_size() > 0 else 0,
                          "type": t.spelling[:80], "elem": self.struct_key(t), "esize": (t.get_canonical().element_type.get_size() if t.get_canonical().kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY) else t.get_size())})

    def walk_body(self, fn, name):
        m = ADDR_NAME.match(name)
        self.cur_addr = m.group(1).lower() if m else self.marker_before(fn.location.file.name, fn.location.line) if fn.location.file else None
        self.cur_used = {}
        self.cur_passed = {}
        self.cur_vrefs = {}
        for ch in fn.get_children():
            if ch.kind == self.ci.CursorKind.COMPOUND_STMT:
                self.walk(ch, name, None, 0)
        # parameters the body reads, and how many of those reads are a bare argument of a call (a pass-through)
        for d in reversed(self.fns):
            if d["name"] == name and d["def"] and d["file"] == fn.location.file.name and d["line"] == fn.location.line:
                d["used"] = [self.cur_used.get(n, 0) for n in d["pnames"]]
                d["passed"] = [self.cur_passed.get(n, 0) for n in d["pnames"]]
                d["vrefs"] = list(self.cur_vrefs.values())
                break

    def walk_expr_children(self, c, name):
        for ch in c.get_children():
            self.walk(ch, name, None, 0)

    def mark_vars(self, c, how, depth=0):
        """every file-scope or static variable inside the expression c is written (how 'w') or has its address taken (how 'a')"""
        CK = self.ci.CursorKind
        if c.kind == CK.DECL_REF_EXPR:
            r = c.referenced
            if r is not None and r.kind == CK.VAR_DECL and r.location.file:
                key = "%s|%s|%d" % (r.spelling, r.location.file.name, r.location.line)
                self.written[key] = self.written.get(key, "") if how in self.written.get(key, "") else self.written.get(key, "") + how
            return
        if depth > 12 or c.kind == CK.CALL_EXPR:
            return
        for ch in c.get_children():
            self.mark_vars(ch, how, depth + 1)

    ASSIGN_OPS = None

    def is_assign(self, c):
        """a BINARY_OPERATOR or COMPOUND_ASSIGNMENT_OPERATOR that stores (=, +=, ...)"""
        try:
            name = c.binary_operator.name
        except Exception:
            return False
        return name.upper().endswith("ASSIGN")      # Assign, AddAssign, ShlAssign, ... (clang.cindex.BinaryOperator)

    def walk(self, c, fname, parent, idx):
        ci = self.ci
        CK = ci.CursorKind
        k = c.kind
        if k == CK.STATIC_ASSERT:
            return          # `_Static_assert(__builtin_classify_type(f(a, b)) == 5, ...)` names the parameters in an unevaluated test: it is no read and no call (Izanagi)
        if k in (CK.BINARY_OPERATOR, CK.COMPOUND_ASSIGNMENT_OPERATOR):
            if self.is_assign(c):
                kids = list(c.get_children())
                if kids:
                    self.mark_vars(kids[0], "w")
        elif k == CK.UNARY_OPERATOR:
            try:
                uk = c.unary_operator.name if hasattr(c, "unary_operator") else None
            except Exception:
                uk = None
            if uk is None:
                toks = [t.spelling for t in c.get_tokens()]
                uk = "INC" if toks and (toks[0] in ("++", "--") or toks[-1] in ("++", "--")) else "ADDR" if toks and toks[0] == "&" else ""
            if uk in ("INC", "DEC", "PREINC", "POSTINC", "PREDEC", "POSTDEC", "PRE_INC", "POST_INC", "PRE_DEC", "POST_DEC"):
                self.mark_vars(c, "w")
            elif uk in ("ADDR", "ADDR_OF", "ADDRESS_OF", "AND"):
                self.mark_vars(c, "a")
        if k == CK.CALL_EXPR:
            self.call(c, fname, parent, idx)
        elif k == CK.DECL_REF_EXPR:
            r = c.referenced
            if r is not None and r.kind == CK.VAR_DECL and r.storage_class in (ci.StorageClass.STATIC, ci.StorageClass.NONE, ci.StorageClass.EXTERN):
                sp = r.semantic_parent
                filescope = sp is not None and sp.kind == CK.TRANSLATION_UNIT
                if (filescope or r.storage_class == ci.StorageClass.STATIC) and not r.type.is_const_qualified():
                    key = (r.spelling, r.location.file.name if r.location.file else "", r.location.line)
                    if key not in self.cur_vrefs:
                        self.cur_vrefs[key] = {"name": r.spelling, "file": key[1], "line": key[2], "static": r.storage_class == ci.StorageClass.STATIC,
                                               "local": not filescope, "size": r.type.get_size()}
            if r is not None and r.kind == CK.PARM_DECL:
                self.cur_used[r.spelling] = self.cur_used.get(r.spelling, 0) + 1
                if parent is not None and parent.kind in (CK.CALL_EXPR, CK.UNEXPOSED_EXPR) and idx >= 0:
                    self.cur_passed[r.spelling] = self.cur_passed.get(r.spelling, 0) + 1
        for i, ch in enumerate(c.get_children()):
            self.walk(ch, fname, c, i)

    def call(self, c, fname, parent, idx):
        ci = self.ci
        CK = ci.CursorKind
        kids = list(c.get_children())
        if not kids:
            return
        callee_expr = kids[0]
        ref = c.referenced
        direct = ref is not None and ref.kind == CK.FUNCTION_DECL
        sh = fn_shape(ci, callee_expr.type)
        args = list(c.get_arguments())
        akinds = []
        for a in args:
            ak = kind_of(ci, a.type)
            src = ak
            if ak == "d":
                ach = list(a.get_children())
                if ach and kind_of(ci, ach[0].type) == "f":
                    src = "f"
            akinds.append([ak, src])
        used = -1
        pk = parent.kind if parent is not None else None
        if pk == CK.COMPOUND_STMT:
            used = 0
        elif pk == CK.IF_STMT and idx >= 1:
            used = 0
        elif pk in (CK.WHILE_STMT, CK.FOR_STMT, CK.DO_STMT, CK.CASE_STMT, CK.DEFAULT_STMT, CK.LABEL_STMT):
            used = -1
        elif pk is not None:
            used = 1
        f, line = self.loc(c)
        toks = ""
        try:
            e = callee_expr.extent
            if e.start.file and e.start.file.name == f and e.start.line == e.end.line:
                toks = self.lines(f)[e.start.line - 1][e.start.column - 1:e.end.column - 1].strip()
            elif e.start.file:
                toks = (self.lines(e.start.file.name)[e.start.line - 1][e.start.column - 1:] or "").strip()
        except Exception:
            toks = ""
        text = ""
        try:
            e = c.extent
            if e.start.file and e.start.file.name == f:
                L = self.lines(f)
                if e.start.line == e.end.line:
                    text = L[e.start.line - 1][e.start.column - 1:e.end.column - 1]
                else:
                    text = chr(10).join([L[e.start.line - 1][e.start.column - 1:]] + L[e.start.line:e.end.line - 1] + [L[e.end.line - 1][:e.end.column - 1]])
        except Exception:
            text = ""
        ckey = None
        if not direct:
            ckey = self.callee_key(callee_expr)
        self.calls.append({"ckey": ckey, "text": text[:400], "in": fname, "ina": getattr(self, "cur_addr", None), "file": f, "line": line, "callee": ref.spelling if direct else None, "indirect": not direct,
                           "ctext": toks[:80], "proto": bool(sh[2]) if sh else None, "ncallee": len(sh[1]) if sh else None,
                           "cparams": sh[1] if sh else None, "variadic": bool(sh[3]) if sh else None, "res": sh[0] if sh else None, "resw": sh[4] if sh else None, "args": akinds, "used": used})


def _callee_key(self, e, depth=0):
    """(struct type, field index, field name, base variable) of an indirect callee expression `table[i].field`, `p->field`, `table[i]`, else None"""
    ci = self.ci
    CK = ci.CursorKind
    if depth > 8:
        return None
    if e.kind == CK.MEMBER_REF_EXPR:
        r = e.referenced
        if r is not None and r.kind == CK.FIELD_DECL:
            par = r.semantic_parent
            idx = -1
            for i, fc in enumerate(x for x in par.get_children() if x.kind == CK.FIELD_DECL):
                if fc.spelling == r.spelling:
                    idx = i
                    break
            base = self.base_var(e)
            try:
                off = r.get_field_offsetof() // 8
            except Exception:
                off = -1
            ssz = par.type.get_size() if par is not None else -1
            return [par.type.get_canonical().spelling if par is not None else "", idx, r.spelling, base, off, ssz, _base_var_init(self, e)]
    if e.kind == CK.DECL_REF_EXPR:
        r = e.referenced
        return ["", -1, "", r.spelling if r is not None else "", 0, 4, None]
    if e.kind == CK.ARRAY_SUBSCRIPT_EXPR:
        kids = list(e.get_children())
        if kids:
            k = self.callee_key(kids[0], depth + 1)
            if k and len(kids) > 1:
                lit = _int_literal(kids[1])
                if lit is not None and k[1] >= 0:      # `table[i].slots[3]`: the field is an array and the slot is its fourth word
                    k = list(k)
                    k[4] = k[4] + 4 * lit
                    k[2] = "%s[%d]" % (k[2], lit)
            return k
    for ch in e.get_children():
        if e.kind in (CK.UNEXPOSED_EXPR, CK.PAREN_EXPR, CK.CSTYLE_CAST_EXPR, CK.UNARY_OPERATOR):
            k = self.callee_key(ch, depth + 1)
            if k:
                return k
            break
    return None


def _base_var(self, e, depth=0):
    CK = self.ci.CursorKind
    if depth > 10:
        return None
    for ch in e.get_children():
        if ch.kind == CK.DECL_REF_EXPR:
            r = ch.referenced
            if r is not None and r.kind in (CK.VAR_DECL, CK.PARM_DECL):
                return r.spelling
        b = self.base_var(ch, depth + 1)
        if b:
            return b
    return None


def _base_var_init(self, e, depth=0):
    """the file-scope variable a local pointer base was initialised from (`KwlnCallback *callbacks = gEffectRecordCallbacks;`), else None"""
    CK = self.ci.CursorKind
    if depth > 10:
        return None
    for ch in e.get_children():
        if ch.kind == CK.DECL_REF_EXPR:
            r = ch.referenced
            if r is not None and r.kind in (CK.VAR_DECL, CK.PARM_DECL):
                if r.kind == CK.VAR_DECL and r.semantic_parent is not None and r.semantic_parent.kind != CK.TRANSLATION_UNIT:
                    for ic in r.get_children():
                        for x in self_walk(ic):
                            if x.kind == CK.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == CK.VAR_DECL                                     and x.referenced.semantic_parent is not None and x.referenced.semantic_parent.kind == CK.TRANSLATION_UNIT:
                                return x.referenced.spelling
                return None
        b = _base_var_init(self, ch, depth + 1)
        if b:
            return b
    return None


def self_walk(c, depth=0):
    yield c
    if depth < 8:
        for ch in c.get_children():
            yield from self_walk(ch, depth + 1)


def _int_literal(c, depth=0):
    CK = _CI.CursorKind
    if c.kind == CK.INTEGER_LITERAL:
        toks = [t.spelling for t in c.get_tokens()]
        try:
            return int(toks[0], 0) if toks else None
        except ValueError:
            return None
    if depth < 4:
        for ch in c.get_children():
            r = _int_literal(ch, depth + 1)
            if r is not None:
                return r
    return None


def _callee_key_wrapper(self, e, depth=0):
    return _callee_key(self, e, depth)


Unit.callee_key = _callee_key_wrapper
Unit.base_var = _base_var


def parse_unit(job):
    path, args, outpath = job
    try:
        ci = load_clang()
        u = Unit(ci, path, args)
        u.run()
        data = {"unit": path, "fns": u.fns, "calls": u.calls, "vars": u.vars, "diags": u.diags, "ptrs": u.ptrs, "inits": u.inits, "written": u.written}
        Path(outpath).write_text(json.dumps(data), encoding="utf-8")
        return path, len(u.fns), len(u.calls), None
    except Exception as e:   # noqa: BLE001
        return path, 0, 0, repr(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("-j", type=int, default=3)
    ap.add_argument("--unit", default="")
    ap.add_argument("--all", action="store_true", help="also the port's own units (src/): the default is the decomp mirror and the carried overrides")
    a = ap.parse_args()
    build = Path(a.build)
    out = Path(a.out) if a.out else build / "abi"
    out.mkdir(parents=True, exist_ok=True)
    cc = json.loads((build / "compile_commands.json").read_text())
    jobs = []
    not_c = 0
    for e in cc:
        f = e["file"]
        if not f.endswith(".c"):      # a Zig source is listed in compile_commands.json under a C-looking command that libclang cannot parse (Izanagi aab3ed056a)
            not_c += 1
            continue
        if "/gen/decomp/" not in f and not a.all:
            continue
        if a.unit and a.unit not in f:
            continue
        toks = shlex.split(e["command"])
        args, skip = [], False
        for t in toks[1:]:
            if skip:
                skip = False
                continue
            if t in ("-o", "-MF", "-MT", "-MQ"):
                skip = True
                continue
            if t in ("-c",) or t == f:
                continue
            if t.startswith(("-ferror-limit", "-Werror")) or t in ("-Wno-error=incompatible-pointer-types",):
                continue
            args.append(t)
        args += ["-ferror-limit=0"] + EXTRA
        h = hashlib.sha1(f.encode()).hexdigest()[:10]
        jobs.append((f, args, str(out / (Path(f).stem + "-" + h + ".json"))))
    if not_c:
        print("abi_facts: %d entries of compile_commands.json are not C sources: skipped, their calls are not audited" % not_c, file=sys.stderr)
    print("abi_facts: %d units -> %s" % (len(jobs), out), file=sys.stderr)
    bad = 0
    with Pool(a.j) as pool:
        for n, (path, nf, nc, err) in enumerate(pool.imap_unordered(parse_unit, jobs), 1):
            if err:
                bad += 1
                print("abi_facts: %s: %s" % (path, err), file=sys.stderr)
            elif n % 50 == 0:
                print("abi_facts: %d/%d" % (n, len(jobs)), file=sys.stderr)
    print("abi_facts: done, %d failed" % bad, file=sys.stderr)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
