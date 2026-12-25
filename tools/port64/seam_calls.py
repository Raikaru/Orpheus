#!/usr/bin/env python3
"""The seam checker of the 64-bit build: host pointers where a callee takes a guest word, guest words where it takes a host pointer.

A port source (src/, compiled for x86_64 as it is) calls functions whose definitions live elsewhere: the decomp's typed C (a `T *`
parameter is a host pointer), the translated asm and overrides (an `int`/`u32` parameter is a guest address: m2c's register ABI),
other port sources. What the caller passes is decided by the declaration it sees, usually a local `extern` written for the i386 build
where a pointer and a guest address are the same number. The 64-bit rewriter fixes this for every call of the mirror (adapt_call in
gptr_rewrite.py: the callee's definition row says which arguments are pointers); port sources are never rewritten, so every call of one
that disagrees with the row is a defect that only a 64-bit run finds (a host address truncated to 32 bits, or a guest address used as a pointer).

Two steps, as the ABI table itself:

  `seam_calls.py collect --src S --out S.calls.json ...`   what every call of S passes and expects (the declaration S sees); the flags are those
                                                           of `unit64.py abi --src S` (cmake/p3/150-port64.cmake runs both)
  `seam_calls.py check --abi abi.json --calls-list FILE`   the calls against the merged table's rows (the definitions): one line per disagreement

A call is a finding when an argument (or the result) is a pointer where the definition's row says integer, or the reverse (floats and
aggregates are not part of this class); a pointer in the `...` of a callee whose definition reads its variable arguments as integers
(m2c's `va_arg(ap, s32)`); a function name passed or cast to such a parameter is a finding of its own kind (`fn`: it needs
p4_fn_h2g_sig, not a cast). The fix is the declaration: write the extern the way the definition takes the argument (`uint32_t` for a
guest word, with P4_H2G / p4_fn_h2g_sig / a guest address at the call), which is the same code on i386 where the conversions are casts.
Accepted findings (a callee whose row is wrong, not the call) go in config/seam_ledger.tsv with a reason."""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

import gptr_rewrite as gr  # noqa: E402

CLASS_LETTER = {"ptr": "p", "int": "i", "float": "x", "other": "o"}


def _strip(n):
    while isinstance(n, dict) and n.get("kind") in ("ParenExpr", "ImplicitCastExpr", "CStyleCastExpr") and n.get("inner"):
        n = n["inner"][0]
    return n


def collect_calls(rw, ast, srcname):
    """every direct call of a function from this source's own text: (callee link name, callee spelling, line, enclosing function, the
    classes the call site passes, the class of the result, whether a pointer-typed argument is a function)"""
    out = []
    local = rw.local_defs
    stack = [(ast, None, None)]
    # an explicit stack, so a deep expression does not hit the recursion limit
    while stack:
        n, parent, fn = stack.pop()
        k = n.get("kind")
        if k == "FunctionDecl" and any(isinstance(c, dict) and c.get("kind") == "CompoundStmt" for c in n.get("inner", ())):
            fn = n.get("name")
        if k == "CallExpr" and n.get("inner"):
            callee = _strip(n["inner"][0])
            rd = callee.get("referencedDecl") if callee.get("kind") == "DeclRefExpr" else None
            sp = None
            r = n.get("range")
            if rd and rd.get("kind") == "FunctionDecl" and r and "offset" in r["begin"]:
                sp = gr.span(n)
            if rd and sp and rw.mine(sp[0], sp[1]):
                decl = rw.decl_by_id.get(rd["id"], {})
                cname = rd["name"]
                name = rw.linked_name(decl, cname)
                f, line, _c = rw.origin_of(sp[0], sp[1])
                qt = rw.qt(n).strip()
                args = []
                for a in n["inner"][1:]:
                    cl = rw.pclass(rw.qt(a))
                    s = _strip(a)
                    raw = rw.pclass(rw.qt(s))
                    isfn = rw.names_function(a) or bool(
                        (c := rw.clq(rw.qt(s)))["ok"] and c["fn"] and c["levels"] == 1)
                    # the register signature of a function passed by name (its own type: what the callee will find registered for it)
                    own = None
                    nn = a
                    while isinstance(nn, dict) and nn.get("kind") in ("ParenExpr", "ImplicitCastExpr", "CStyleCastExpr") and nn.get("inner"):
                        nn = nn["inner"][0]
                    if isinstance(nn, dict) and nn.get("kind") == "DeclRefExpr" and (nn.get("referencedDecl") or {}).get("kind") == "FunctionDecl":
                        own = rw.sig_string(nn["referencedDecl"]["type"]["qualType"])
                        fname = rw.linked_name(rw.decl_by_id.get(nn["referencedDecl"]["id"], {}), nn["referencedDecl"]["name"])
                    else:
                        fname = None
                    args.append([CLASS_LETTER.get(cl, "o"), CLASS_LETTER.get(raw, "o"), 1 if isfn else 0, own, fname])
                pk = parent.get("kind") if parent is not None else None
                used = pk not in ("CompoundStmt", "ForStmt", "DoStmt", "CaseStmt", "DefaultStmt", "LabelStmt", "IfStmt", "WhileStmt", "SwitchStmt") or (
                    pk in ("IfStmt", "WhileStmt", "SwitchStmt") and parent.get("inner") and parent["inner"][0].get("id") == n.get("id"))
                prototyped = rw.split_params(rw.qt(callee)) is not None
                dsp = gr.name_span(decl) if decl else None
                if dsp:
                    df, dline, _dc = rw.origin_of(dsp[0], dsp[1])
                    declared = f"{os.path.relpath(df, rw.root).replace(chr(92), '/')}:{dline}"
                else:
                    declared = "?"
                out.append({
                    "callee": name, "spelled": cname, "file": os.path.relpath(f, rw.root).replace("\\", "/"), "line": line, "in": fn,
                    "args": args, "ret": None if qt == "void" else CLASS_LETTER.get(rw.pclass(qt), "o"), "used": bool(used),
                    "proto": prototyped, "local": cname in local, "variadic": "..." in rw.qt(callee), "decl": declared})
        for c in n.get("inner", ()):
            if isinstance(c, dict):
                stack.append((c, n, fn))
    out.reverse()
    return out


def const_value(n):
    """the value of an integer constant expression of the AST (the numeric signature a P4_SIG macro expands to), or None"""
    if not isinstance(n, dict):
        return None
    k = n.get("kind")
    if k == "ConstantExpr" and "value" in n:
        try:
            return int(n["value"])
        except ValueError:
            pass
    if k == "IntegerLiteral":
        return int(n["value"])
    if k in ("ParenExpr", "ImplicitCastExpr", "CStyleCastExpr", "ConstantExpr") and n.get("inner"):
        v = const_value(n["inner"][0])
        if v is not None and k == "CStyleCastExpr":
            qt = n.get("type", {}).get("qualType", "")
            if "32" in qt or qt in ("unsigned int", "u32"):
                v &= 0xFFFFFFFF
        return v
    if k == "UnaryOperator" and n.get("inner"):
        v = const_value(n["inner"][0])
        return None if v is None else {"-": -v, "+": v, "~": ~v, "!": int(not v)}.get(n.get("opcode"))
    if k == "BinaryOperator" and len(n.get("inner", ())) == 2:
        a, b = const_value(n["inner"][0]), const_value(n["inner"][1])
        if a is None or b is None:
            return None
        op = n.get("opcode")
        ops = {"|": lambda: a | b, "&": lambda: a & b, "^": lambda: a ^ b, "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
               "<<": lambda: a << b, ">>": lambda: a >> b}
        return ops[op]() & 0xFFFFFFFF if op in ops else None
    return None


def decode_sig(v):
    """P4_SIG's numeric form -> letters ("pii": the result class then one letter per parameter: p pointer, f function pointer, x float, i integer)"""
    n = (v >> 8) & 0xF       # bits 8..11: the function-pointer flags start at bit 12 (Izanagi 933f20cf1e)
    out = "x" if v >> 24 & 1 else ("p" if v & 1 else "i")
    for j in range(n):
        out += "x" if v >> (18 + j) & 1 else ("f" if v >> (12 + j) & 1 else ("p" if v >> (1 + j) & 1 else "i"))
    return out


def collect_indirect(rw, ast):
    """the indirect calls the port makes into guest code, `((T (*)(...))p4_fn_g2h_sig(addr, SIG))(args)`: the signature the site declares to the
    function table (what the adapter converts) against the types of the call it makes. -> [{file, line, in, site, type}]"""
    out = []
    stack = [(ast, None)]
    while stack:
        n, fn = stack.pop()
        k = n.get("kind")
        if k == "FunctionDecl" and any(isinstance(c, dict) and c.get("kind") == "CompoundStmt" for c in n.get("inner", ())):
            fn = n.get("name")
        if k == "CallExpr" and n.get("inner"):
            chain, c = [], n["inner"][0]
            while isinstance(c, dict):
                chain.append(c)
                if c.get("kind") in ("ParenExpr", "ImplicitCastExpr", "CStyleCastExpr") and c.get("inner"):
                    c = c["inner"][0]
                else:
                    break
            tgt = chain[-1] if chain else {}
            sp = gr.span(n) if n.get("range") and "offset" in n["range"]["begin"] else None
            if tgt.get("kind") == "CallExpr" and tgt.get("inner") and len(tgt["inner"]) >= 3 and sp and rw.mine(sp[0], sp[1]):
                cal = _strip(tgt["inner"][0])
                rd = cal.get("referencedDecl") if cal.get("kind") == "DeclRefExpr" else None
                if rd and rd.get("name") == "p4_fn_g2h_sig":
                    f, line, _c = rw.origin_of(sp[0], sp[1])
                    # the function-pointer type the callee expression is cast to (a typedef name resolves through the unit's typedefs)
                    ft = next((rw.qt(x) for x in chain[:-1] if x.get("kind") == "CStyleCastExpr"), None) or                         next((rw.qt(x) for x in chain[:-1] if "(*" in rw.qt(x)), None)
                    val = const_value(tgt["inner"][2])
                    # the types the call passes: its own arguments after conversion (a cast function type is what the call is compiled against)
                    site = decode_sig(val) if val is not None and val & 0x80000000 else None
                    letters = rw.sig_string(ft) if ft else None
                    out.append({"file": os.path.relpath(f, rw.root).replace("\\", "/"), "line": line, "in": fn, "site": site,
                                "type": letters, "known": val is not None and bool(val & 0x80000000)})
        for c in n.get("inner", ()):
            if isinstance(c, dict):
                stack.append((c, fn))
    return out


def cmd_collect(a):
    import unit64
    flags = ["-DP4_PC=1", "-include", "p4pc/compat.h", f"-I{a.root}/include", f"-I{a.root}/engine/include", f"-I{a.root}/engine/games/p3fes"] + a.cflag
    flags = unit64.T64 + flags
    src = os.path.abspath(a.src)
    work = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(work, exist_ok=True)
    ipath = os.path.join(work, os.path.basename(src) + ".seam.i")
    root = unit64.port_source_root(a.root, src)
    gr.preprocess(src, flags, ipath, a.clang, (a.out + ".d", a.out))
    try:
        ast = gr.load_ast(ipath, gr.stage2_flags(flags), a.clang)
        gr._MAIN[0] = os.path.abspath(ipath)
        rw = gr.Rewriter(ast, root, ifile=ipath)
        rw.index(ast)
        calls = collect_calls(rw, ast, src)
        indirect = collect_indirect(rw, ast)
    finally:
        os.remove(ipath)
    text = json.dumps({"calls": calls, "indirect": indirect}, sort_keys=True)
    if not (os.path.exists(a.out) and open(a.out, encoding="utf-8").read() == text):
        with open(a.out, "w", encoding="utf-8") as stream:
            stream.write(text)


def load_ledger(path):
    """config/seam_ledger.tsv: `callee<TAB>kind<TAB>reason` (kind: arg0..argN, ret, va, or * for every finding of the callee)"""
    rows = {}
    if path and os.path.exists(path):
        for ln in open(path, encoding="utf-8"):
            if not ln.strip() or ln.startswith("#"):
                continue
            f = ln.rstrip("\n").split("\t")
            if len(f) >= 3:
                rows[(f[0], f[1])] = f[2]
    return rows


def findings(table, calls_files):
    """[(file, line, in-function, callee, kind, text, detail)] where a call and the callee's definition disagree about pointer versus
    integer; detail = (declaration "file:line", class the call passes, class the definition wants, the argument is a function)"""
    out = set()
    for cf in calls_files:
        with open(cf, encoding="utf-8") as stream:
            data = json.load(stream)
        calls = data["calls"] if isinstance(data, dict) else data
        for c in (data.get("indirect", ()) if isinstance(data, dict) else ()):
            site, typ = c.get("site"), c.get("type")
            if not c.get("known"):
                continue         # a computed signature word (not a P4_SIG constant): the site is not checkable
            if typ is None:
                out.add((c["file"], c["line"], c["in"], "p4_fn_g2h_sig", "sig", "the call's function type has no register signature (struct, `...`, > 6 parameters) next to a P4_SIG site",
                         ("?", "?", "?", False)))
                continue
            if site is None or len(site) != len(typ) or any((x == "p" or x == "f") != (y == "p" or y == "f") or ((x == "x") != (y == "x")) or (x == "f") != (y == "f")
                                                          for x, y in zip(site, typ)):
                out.add((c["file"], c["line"], c["in"], "p4_fn_g2h_sig", "sig",
                         f"the site declares the signature `{site}` to the function table, the call it makes is `{typ}` (result, parameters: p pointer, f function pointer, x float, i integer)",
                         ("?", "?", "?", False)))
        for c in calls:
            d = table.get(c["callee"])
            if not d or c["local"] and c["proto"]:
                continue
            params = d["params"]
            partial = bool(d.get("skip") and d["ret"] != "other" and not d.get("va") and c["proto"]
                           and any(p is None for p in params) and all(p is None or p["cls"] != "other" for p in params))
            if d.get("skip") and not partial:
                continue
            decl = c.get("decl", "?")
            want_all = [(p or {"cls": "other"}) for p in params]
            for i in range(min(len(c["args"]), len(want_all))):
                have = c["args"][i][0]
                want = CLASS_LETTER.get(want_all[i]["cls"], "o")
                if (have == "p") != (want == "p") and "x" not in (have, want) and "o" not in (have, want):
                    what = "host pointer" if have == "p" else "integer"
                    row = "a guest word (integer)" if want == "i" else "a host pointer"
                    isfn = bool(c["args"][i][2])
                    if isfn and have == "p":
                        what = "host function pointer"
                    out.add((c["file"], c["line"], c["in"], c["callee"], f"arg{i}",
                             f"{what} passed, the definition takes {row}  [declared {decl}]", (decl, have, want, isfn)))
            for i in range(min(len(c["args"]), len(want_all))):
                # a function passed where the callee calls it through another register ABI than the function has (the rewriter wraps these in
                # p4_fn_adapt; port code is not rewritten): the classes of the function's own signature against the callback type the row records
                fs, own = want_all[i].get("fsig"), (c["args"][i][3] if len(c["args"][i]) > 3 else None)
                fn_row = table.get(c["args"][i][4]) if len(c["args"][i]) > 4 and c["args"][i][4] else None
                if fn_row is not None:
                    own = gr.Rewriter.abi_sig_string(fn_row) or own      # what the function table registers for it is its definition's row
                if fs and own and c["args"][i][0] == "p" and want_all[i]["cls"] == "ptr":
                    m = min(len(own), len(fs))
                    if [gr.letter_class(ch) for ch in own][:m] != [gr.letter_class(ch) for ch in fs][:m]:
                        out.add((c["file"], c["line"], c["in"], c["callee"], f"fn{i}",
                                 f"the function passed is `{own}`, the callee calls it as `{fs}` (result, parameters: p pointer, x float, i integer): wrap it in p4_fn_adapt  [declared {decl}]",
                                 (decl, "p", "p", True)))
            if d.get("va") == "int":
                for i in range(len(want_all), len(c["args"])):
                    if c["args"][i][0] == "p":
                        out.add((c["file"], c["line"], c["in"], c["callee"], "va",
                                 f"host pointer in the variable arguments (arg{i}), the definition reads them as integers",
                                 (decl, "p", "i", False)))
            if c["ret"] and d["ret"]:
                have, want = c["ret"], CLASS_LETTER.get(d["ret"], "o")
                if (have == "p") != (want == "p") and "x" not in (have, want) and "o" not in (have, want):
                    out.add((c["file"], c["line"], c["in"], c["callee"], "ret",
                             f"the call is declared to return {'a pointer' if have == 'p' else 'an integer'}, the definition returns "
                             f"{'a host pointer' if want == 'p' else 'a guest word (integer)'}  [declared {decl}]", (decl, have, want, False)))
    return sorted(out, key=lambda r: r[:6])


def _collect_job(job):
    ns = argparse.Namespace(**job)
    try:
        cmd_collect(ns)
    except Exception as exc:  # noqa: BLE001
        return job["src"], repr(exc)
    return job["src"], None


def cmd_collect_all(a):
    """the `unit64.py abi --src S ... --cflag=F` commands of a generated build.ninja -> one `collect` per S, the same flags"""
    import shlex
    from multiprocessing import Pool
    jobs, seen = [], set()
    with open(a.ninja, encoding="utf-8") as stream:
        for line in stream:
            if "unit64.py" not in line or " abi " not in line or "--src" not in line:
                continue
            words = shlex.split(line.strip().split("COMMAND = ", 1)[-1])
            try:
                words = words[next(i for i, w in enumerate(words) if w.endswith("unit64.py")):]
            except StopIteration:
                continue
            opts = {"cflag": []}
            i = 2
            while i < len(words):
                w = words[i]
                if w.startswith("--cflag="):
                    opts["cflag"].append(w[len("--cflag="):])
                elif w in ("--src", "--root", "--clang", "--gen") and i + 1 < len(words):
                    opts[w[2:]] = words[i + 1]
                    i += 1
                i += 1
            if "src" not in opts or opts["src"] in seen or "root" not in opts:
                continue
            seen.add(opts["src"])
            root = os.path.abspath(a.root or opts["root"])
            rel = os.path.relpath(opts["src"], opts["root"]).replace("\\", "/")
            jobs.append({"root": root, "src": opts["src"], "out": os.path.join(a.out_dir, rel + ".calls.json"), "clang": a.clang or opts.get("clang", "clang"), "cflag": opts["cflag"]})
    jobs.sort(key=lambda j: j["src"])
    bad = 0
    with Pool(a.jobs) as pool:
        for src, err in pool.imap_unordered(_collect_job, jobs):
            if err:
                bad += 1
                print(f"seam_calls: {src}: {err}", file=sys.stderr)
    listing = os.path.join(a.out_dir, "calls.list")
    with open(listing, "w", encoding="utf-8") as stream:
        stream.write("".join(j["out"] + "\n" for j in jobs))
    print(f"seam_calls: {len(jobs)} sources collected into {a.out_dir} ({bad} failed); check them with --calls-list {listing}", file=sys.stderr)
    return 1 if bad else 0


def cmd_check(a):
    with open(a.abi, encoding="utf-8") as stream:
        table = json.load(stream)
    files = [ln.strip() for ln in open(a.calls_list, encoding="utf-8")] if a.calls_list else []
    files += a.calls
    files = [f for f in files if f and os.path.exists(f)]
    rows = findings(table, files)
    ledger = load_ledger(a.ledger)
    used, new = set(), []
    for r in rows:
        key = next((k for k in ((r[3], r[4]), (r[3], "*")) if k in ledger), None)
        if key:
            used.add(key)
        else:
            new.append(r)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as stream:
            json.dump([list(r[:6]) + [list(r[6])] for r in new], stream, indent=0)
    for f, line, fn, callee, kind, text, _detail in new:
        print(f"{f}:{line}: {fn or '-'}: {callee} {kind}: {text}")
    stale = sorted(set(ledger) - used)
    if stale and a.strict:
        for k in stale:
            print(f"seam: stale ledger row {k[0]} {k[1]}")
    print(f"seam_calls: {len(files)} sources, {len(rows)} findings, {len(rows) - len(new)} accepted in the ledger, {len(new)} new"
          + (f", {len(stale)} stale ledger rows" if stale else ""), file=sys.stderr)
    failed = bool(new or (stale and a.strict)) and not a.report
    if a.stamp and not failed:
        with open(a.stamp, "w", encoding="utf-8") as stream:
            stream.write(f"{len(files)} sources, {len(rows)} findings, {len(rows) - len(new)} accepted\n")
    return 1 if failed else 0


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("collect")
    k.add_argument("--root", required=True)
    k.add_argument("--src", required=True)
    k.add_argument("--out", required=True)
    k.add_argument("--clang", default="clang")
    k.add_argument("--cflag", action="append", default=[])
    ka = sub.add_parser("collect-all")
    ka.add_argument("--ninja", required=True, help="the generated build.ninja of a 64-bit build tree")
    ka.add_argument("--root", default="", help="the source root (default: the one the ABI commands name)")
    ka.add_argument("--out-dir", required=True)
    ka.add_argument("--clang", default="")
    ka.add_argument("-j", "--jobs", type=int, default=2)
    c = sub.add_parser("check")
    c.add_argument("--abi", required=True)
    c.add_argument("--calls", nargs="*", default=[])
    c.add_argument("--calls-list", help="a file with one calls.json path per line")
    c.add_argument("--ledger")
    c.add_argument("--strict", action="store_true")
    c.add_argument("--stamp", help="written when the check passes (the build's up-to-date marker)")
    c.add_argument("--report", action="store_true", help="print the findings and exit 0")
    c.add_argument("--json", help="write the new findings here (file, line, function, callee, kind, text, detail)")
    a = p.parse_args()
    if a.cmd == "collect":
        cmd_collect(a)
        return
    if a.cmd == "collect-all":
        sys.exit(cmd_collect_all(a))
    sys.exit(cmd_check(a))


if __name__ == "__main__":
    main()
