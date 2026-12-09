#!/usr/bin/env python3
"""audit_bounds_ast.py DECOMP_CHECKOUT OUT.tsv [-j N]  -- libclang scan of the decomp's own source (src/**/*.c, both with and without -DNON_MATCHING) for array subscripts whose index range can leave the
declared dimension.  Needs `pip install clang` (libclang); not part of the build (the p4pc-ci image has no python clang module): the census tool of docs/p3/bug-classes.md class 24, run by hand.
It finds what tools/p3/audit_bounds.py cannot: a loop that is still a loop in the optimised IR (a 12-iteration loop over a local of 6 shows no trap yet).

Static, flow-insensitive, conservative where it is cheap to be:  an index range comes from constants, enum constants, the induction variable
of an enclosing `for (i = a; i < K; i++)` (or the bound of an enclosing `while (i < K)` / `if (i < K)` guard), + - * / % & of those and casts.
Reports a row when the highest index the range allows is >= the array dimension (or the lowest is < 0):

  kind C  constant index
  kind L  induction variable of a for loop (the loop's own bound exceeds the dimension)
  kind G  guarded by an `if`/`while` comparison with a constant that exceeds the dimension
  kind M  index masked with `& K` or reduced `% K` where K exceeds the dimension (the value can reach K-1)
  kind D  index is `var +- c` where var has a range of kind L/G (the offset pushes it out)

Output columns: file line col kind function array dim lo hi expr context
"""
import os, sys, re, ctypes, multiprocessing as mp
import clang.cindex as ci
from clang.cindex import CursorKind as K, TypeKind as T

ROOT = None
BASE = ['--target=mipsel-unknown-elf', '-mabi=32', '-std=gnu89', '-fms-extensions', '-fno-builtin', '-w', '-ferror-limit=0']

def rel(root, path):
    p = os.path.abspath(path).replace('\\', '/')
    return p[len(root) + 1:] if p.startswith(root + '/') else None

INTK = (K.INTEGER_LITERAL, K.CHARACTER_LITERAL)

_FILES = {}

def file_bytes(name):
    b = _FILES.get(name)
    if b is None:
        try:
            b = _FILES[name] = open(name, 'rb').read()
        except OSError:
            b = _FILES[name] = b''
    return b

def raw(c):
    """source text of the cursor's extent (expansion range), as str"""
    e = c.extent
    f = e.start.file
    if f is None:
        return ''
    b = file_bytes(f.name)
    return b[e.start.offset:e.end.offset].decode('latin-1')

def tok_text(c):
    return ' '.join(raw(c).split())

def skip(c):
    while c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and True:
        ch = list(c.get_children())
        if len(ch) != 1:
            break
        c = ch[0]
    return c

def lit_value(c):
    s = raw(c).strip()
    if s.startswith("'"):
        try:
            return ord(s[1]) if s[1] != '\\' else {'n': 10, 't': 9, 'r': 13, '0': 0}.get(s[2], None)
        except Exception:
            return None
    s = s.rstrip('uUlL')
    try:
        return int(s, 0)
    except ValueError:
        return None

class Rng:
    """interval with the kind tag of where its upper/lower bound came from"""
    __slots__ = ('lo', 'hi', 'kind')
    def __init__(self, lo, hi, kind):
        self.lo, self.hi, self.kind = lo, hi, kind

def merge_kind(a, b):
    order = 'CLGMD'
    return a if order.index(a) >= order.index(b) else b

def evalr(c, env):
    """Rng for an integer expression or None"""
    c = skip(c) if c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) else c
    k = c.kind
    if k in INTK:
        v = lit_value(c)
        return Rng(v, v, 'C') if v is not None else None
    if k == K.DECL_REF_EXPR:
        r = c.referenced
        if r is not None and r.kind == K.ENUM_CONSTANT_DECL:
            return Rng(r.enum_value, r.enum_value, 'C')
        if r is not None and r.kind in (K.VAR_DECL, K.PARM_DECL):
            e = env.get(r.hash)
            if e:
                return Rng(e[0], e[1], e[2])
        return None
    if k == K.CSTYLE_CAST_EXPR:
        ch = list(c.get_children())
        return evalr(ch[-1], env) if ch else None
    if k == K.UNARY_OPERATOR:
        ch = list(c.get_children())
        t0 = raw(c).lstrip()[:1]
        if ch and t0 == '-':
            r = evalr(ch[0], env)
            if r and r.lo is not None and r.hi is not None:
                return Rng(-r.hi, -r.lo, r.kind)
        if ch and t0 == '+':
            return evalr(ch[0], env)
        return None
    if k == K.BINARY_OPERATOR:
        ch = list(c.get_children())
        if len(ch) != 2:
            return None
        op = binop(c, ch)
        a, b = evalr(ch[0], env), evalr(ch[1], env)
        if op == '&':
            for y in (a, b):
                if y is not None and y.lo is not None and y.lo == y.hi and y.lo >= 0:
                    return Rng(0, y.lo, 'C' if (a is not None and b is not None and a.lo == a.hi and b.lo == b.hi) else 'M')
            return None
        if op == '%':
            if b and b.lo is not None and b.lo == b.hi and b.lo > 0:
                if a and a.lo is not None and a.hi is not None and a.lo >= 0:
                    return Rng(0, min(b.lo - 1, a.hi), merge_kind('M', a.kind) if a.hi >= b.lo else a.kind)
                return Rng(None, b.lo - 1, 'M')
            return None
        if op in ('+', '-', '*'):
            if a is None or b is None:
                return None
            if op == '+':
                lo = None if a.lo is None or b.lo is None else a.lo + b.lo
                hi = None if a.hi is None or b.hi is None else a.hi + b.hi
            elif op == '-':
                lo = None if a.lo is None or b.hi is None else a.lo - b.hi
                hi = None if a.hi is None or b.lo is None else a.hi - b.lo
            else:
                if None in (a.lo, a.hi, b.lo, b.hi):
                    return None
                ps = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi]
                lo, hi = min(ps), max(ps)
            kd = merge_kind(a.kind, b.kind)
            if kd in ('L', 'G') and (a.lo != a.hi or b.lo != b.hi) and (a.lo == a.hi or b.lo == b.hi):
                kd = 'D' if kd in ('L', 'G') else kd
            return Rng(lo, hi, kd)
        if op in ('/', '>>'):
            if a and b and a.lo is not None and a.hi is not None and b.lo is not None and b.lo == b.hi and b.lo > 0 and a.lo >= 0:
                if op == '/':
                    return Rng(a.lo // b.lo, a.hi // b.lo, a.kind)
                return Rng(a.lo >> b.lo, a.hi >> b.lo, a.kind)
            return None
        if op == '<<':
            if a and b and None not in (a.lo, a.hi, b.lo, b.hi) and b.lo == b.hi and 0 <= b.lo < 30:
                return Rng(a.lo << b.lo, a.hi << b.lo, a.kind)
        return None
    if k == K.CONDITIONAL_OPERATOR:
        return None
    return None

OPRE = re.compile(r'[^\s()]+')

def binop(c, ch):
    # operator spelling: the text between the two operand extents
    e = c.extent
    f = e.start.file
    if f is None:
        return None
    b = file_bytes(f.name)
    mid = b[ch[0].extent.end.offset:ch[1].extent.start.offset].decode('latin-1')
    m = OPRE.search(mid)
    return m.group(0) if m else None

def array_dim(c):
    """(dim, name) when expression c (before decay) has a constant array type"""
    c = skip(c)
    t = c.type
    if t.kind == T.CONSTANTARRAY:
        return t.get_array_size(), c
    return None, None

def expr_name(c):
    c = skip(c)
    s = tok_text(c)
    return s if len(s) < 70 else s[:67] + '...'

def root_kind(c):
    """what object the array lives in: LOCAL (automatic variable), STATIC (static/global variable) or PTR (through a pointer / call: unknown object)"""
    for _ in range(40):
        c = skip(c)
        k = c.kind
        if k == K.DECL_REF_EXPR:
            r = c.referenced
            if r is None:
                return '?'
            if r.kind == K.PARM_DECL:
                return 'PARM'
            if r.kind == K.VAR_DECL:
                sp = r.semantic_parent
                if sp is not None and sp.kind in (K.FUNCTION_DECL,):
                    return 'STATIC' if r.storage_class == ci.StorageClass.STATIC else 'LOCAL'
                return 'STATIC'
            return '?'
        if k == K.MEMBER_REF_EXPR:
            ch = list(c.get_children())
            if not ch:
                return '?'
            b = skip(ch[0])
            if b.type.kind == T.POINTER:
                return 'PTR'
            c = b
            continue
        if k == K.ARRAY_SUBSCRIPT_EXPR:
            ch = list(c.get_children())
            if not ch:
                return '?'
            b = skip(ch[0])
            if b.type.kind == T.POINTER:
                return 'PTR'
            c = b
            continue
        return 'PTR'
    return '?'

def loop_var(c):
    """declaration hash of a DECL_REF_EXPR to a local/param variable"""
    c = skip(c)
    if c.kind == K.DECL_REF_EXPR and c.referenced is not None and c.referenced.kind in (K.VAR_DECL, K.PARM_DECL):
        return c.referenced.hash
    return None

def header_parts(c):
    """for a FOR_STMT cursor: (init, cond, inc, body) cursors (None when absent) using the ';' offsets of its header"""
    text = raw(c)
    base = c.extent.start.offset
    depth = 0
    semis = []
    rparen = None
    started = False
    for i, ch_ in enumerate(text):
        if ch_ == '(':
            depth += 1
            started = True
        elif ch_ == ')':
            depth -= 1
            if started and depth == 0:
                rparen = base + i
                break
        elif ch_ == ';' and depth == 1:
            semis.append(base + i)
    if len(semis) != 2 or rparen is None:
        return None
    init = cond = inc = body = None
    for ch in c.get_children():
        o = ch.extent.start.offset
        if o < semis[0]:
            init = ch
        elif o < semis[1]:
            cond = ch
        elif o < rparen:
            inc = ch
        else:
            body = ch
    return init, cond, inc, body

def cmp_bound(cond, env):
    """cond is `v < K`, `v <= K`, `v != K`, `K > v`...: (varhash, hi) upper bound on v inside the guarded statement"""
    cond = skip(cond)
    if cond.kind != K.BINARY_OPERATOR:
        return None
    ch = list(cond.get_children())
    if len(ch) != 2:
        return None
    op = binop(cond, ch)
    a, b = ch
    if op in ('<', '<=', '!='):
        v = loop_var(a)
        r = evalr(b, env)
        if v is None:
            return None
    elif op in ('>', '>='):
        v = loop_var(b)
        r = evalr(a, env)
        op = {'>': '<', '>=': '<='}[op]
        if v is None:
            return None
    else:
        return None
    if r is None or r.hi is None:
        return None
    hi = r.hi - 1 if op == '<' else r.hi
    if op == '!=':
        hi = r.hi - 1
    return v, hi

def step_dir(inc):
    if inc is None:
        return 0
    t = raw(inc)
    if '++' in t or '+=' in t:
        return 1
    if '--' in t or '-=' in t:
        return -1
    return 0

class Scanner:
    def __init__(self, tu, root, out):
        self.tu = tu
        self.root = root
        self.out = out
        self.seen = set()
        self.func = '?'

    def report(self, c, kind, dim, name, r):
        loc = c.location
        if loc.file is None:
            return
        rp = rel(self.root, loc.file.name)
        if rp is None:
            return
        key = (rp, loc.line, loc.column, dim)
        if key in self.seen:
            return
        self.seen.add(key)
        self.out.append((rp, loc.line, loc.column, kind, self.func, expr_name(name), dim, r.lo, r.hi, root_kind(name), tok_text(c)[:110]))

    def check_index(self, c, dim, name, idx, env):
        r = evalr(idx, env)
        if r is None:
            return
        over = r.hi is not None and r.hi >= dim
        under = r.lo is not None and r.lo < 0 and r.kind in ('C', 'L', 'D')
        if over or under:
            self.report(c, r.kind, dim, name, r)

    def visit(self, c, env):
        k = c.kind
        if k == K.FUNCTION_DECL and c.is_definition():
            self.func = c.spelling
        if k == K.ARRAY_SUBSCRIPT_EXPR:
            ch = list(c.get_children())
            if len(ch) == 2:
                dim, name = array_dim(ch[0])
                if dim is not None and dim > 0:
                    self.check_index(c, dim, name, ch[1], env)
        elif k == K.BINARY_OPERATOR:
            ch = list(c.get_children())
            if len(ch) == 2:
                for a, b in ((ch[0], ch[1]), (ch[1], ch[0])):
                    dim, name = array_dim(a)
                    if dim is not None and dim > 0 and binop(c, ch) == '+':
                        self.check_index(c, dim, name, b, env)
                        break
        elif k == K.FOR_STMT:
            hp = header_parts(c)
            if hp:
                init, cond, inc, body = hp
                env2 = dict(env)
                cb = cmp_bound(cond, env) if cond is not None else None
                if cb:
                    v, hi = cb
                    lo = None
                    sd = step_dir(inc)
                    if init is not None and sd == 1:
                        ich = list(skip(init).get_children()) if skip(init).kind == K.BINARY_OPERATOR else []
                        if len(ich) == 2 and loop_var(ich[0]) == v:
                            r0 = evalr(ich[1], env)
                            if r0 is not None and r0.lo is not None:
                                lo = r0.lo
                    env2[v] = (lo, hi, 'L')
                for ch in c.get_children():
                    self.visit(ch, env2 if ch is body or (body is not None and ch == body) else env)
                return
        elif k in (K.WHILE_STMT, K.IF_STMT):
            ch = list(c.get_children())
            if ch:
                cb = cmp_bound(ch[0], env)
                if cb:
                    v, hi = cb
                    env2 = dict(env)
                    prev = env.get(v)
                    env2[v] = (prev[0] if prev else None, hi if not prev or prev[1] is None else min(hi, prev[1]), prev[2] if prev else 'G')
                    self.visit(ch[0], env)
                    if len(ch) > 1:
                        self.visit(ch[1], env2)
                    for x in ch[2:]:
                        self.visit(x, env)
                    return
        for ch in c.get_children():
            self.visit(ch, env)

def in_tree(root, c):
    f = c.location.file
    return f is not None and rel(root, f.name) is not None

def scan_unit(job):
    path, root, args = job
    idx = ci.Index.create()
    try:
        tu = idx.parse(path, args=args)
    except Exception as e:
        return path, None, str(e)
    out = []
    sc = Scanner(tu, root, out)
    sys.setrecursionlimit(20000)
    for top in tu.cursor.get_children():
        f = top.location.file
        if f is None or not (rel(root, f.name) or '').startswith('src/'):
            continue
        sc.func = '?'
        try:
            sc.visit(top, {})
        except RecursionError:
            pass
    return path, out, None

def main():
    argv = sys.argv[1:]
    def opt(name, default=None):
        if name in argv:
            i = argv.index(name)
            v = argv[i + 1]
            del argv[i:i + 2]
            return v
        return default
    nj = int(opt('-j', '2'))
    mirror = opt('--mirror')                 # the build's gen/ directory: scan the mirror units with their own flags (vendor units included)
    libclang = opt('--libclang')             # path of libclang.so/.dll when the bindings do not find it
    target = opt('--target-flags', '--target=i386-linux-gnu -m32 -DP4_PC=1 -mfpmath=sse -msse2 -ffp-contract=off -D_FILE_OFFSET_BITS=64 -malign-double')
    if libclang:
        ci.Config.set_library_file(libclang)
    outp = argv[1]
    jobs = []
    if mirror:
        root = os.path.abspath(mirror + '/decomp').replace('\\', '/')
        incs = os.path.abspath(argv[0] + '/include').replace('\\', '/')
        for ln in open(mirror + '/units.txt', encoding='utf-8', errors='replace'):
            if '|' not in ln:
                continue
            path, flags = ln.rstrip('\n').split('|', 1)
            args = ['-w', '-ferror-limit=0'] + target.split() + ['-include', 'p4pc/compat.h', '-I' + incs] + [f for f in flags.split('\t') if f]
            jobs.append((path, root, args))
    else:
        root = os.path.abspath(argv[0]).replace('\\', '/')
        files = []
        for dp, dn, fn in os.walk(root + '/src'):
            for f in fn:
                if f.endswith('.c'):
                    files.append(os.path.join(dp, f).replace('\\', '/'))
        # unity parts are included by their unit: they are parsed with it
        for f in sorted(files):
            for nm in (False, True):
                args = BASE + ['-I' + root + '/include', '-I' + root + '/src'] + (['-DNON_MATCHING'] if nm else [])
                jobs.append((f, root, args))
    rows = {}
    fails = []
    with mp.Pool(nj) as pool:
        for path, out, err in pool.imap_unordered(scan_unit, jobs, chunksize=2):
            if out is None:
                fails.append((path, err))
                continue
            for r in out:
                rows.setdefault((r[0], r[1], r[2], r[6]), r)
    with open(outp, 'w') as o:
        o.write('file\tline\tcol\tkind\tfunction\tarray\tdim\tlo\thi\troot\texpr\n')
        for key in sorted(rows):
            o.write('\t'.join(str(x) for x in rows[key]) + '\n')
    print('rows', len(rows), 'fails', len(fails))
    for p, e in fails[:10]:
        print('FAIL', p, e)

if __name__ == '__main__':
    main()
