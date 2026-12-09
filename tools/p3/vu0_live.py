#!/usr/bin/env python3
"""Static audit of the VU0 register file's leftovers (docs/p3/OVERHEAD-PLAN.md section 6 row 8, config/rwclean/port/rwc_vu0.c).

The clean layer's VU0 providers (RwMatrixMultiply, RwV3dTransformPoint(s)/Vector(s)) leave registers behind as retail's do. Which of those leftovers can any code read? This tool
reads the C files the build compiles for VU0 code (the generated mirror gen/decomp, the generated translations, the library's units: every `p4_vu0_*(...)` helper call has literal
register numbers, the header macros are expanded) and, per function, in text order, reports every read of a provider-written lane (vf1-vf13, acc xyz) that is not covered by a write in
the same function since the last call (a call may be a provider, so it clobbers): 'entry' = nothing wrote the lane before the read in the function, 'call:<names>' = the last write is
before a call to <names>. A register that never shows up here cannot reach a reader through a provider's store, whichever route the game takes.

    vu0_live.py FILE...          (e.g. `find gen/decomp gen/p4rw/decomp/src/promoted -name '*.c' -o -name '*.h'`)
"""
import re
import sys
import collections

CONST = {'P4_VU_X': 8, 'P4_VU_Y': 4, 'P4_VU_Z': 2, 'P4_VU_W': 1, 'P4_VU_XYZ': 14, 'P4_VU_XYZW': 15,
         'P4_VU_ACC': 32, 'P4_VU_BC_X': 0, 'P4_VU_BC_Y': 1, 'P4_VU_BC_Z': 2, 'P4_VU_BC_W': 3, 'P4_VU_NOBC': -1}

CALL = re.compile(r'\b(p4_vu0_(?:mul|add|sub|madd|msub|mulq|move|opmula|opmsub|itof|ftoi|lqc2|sqc2|qmtc2|qmfc2|cfc2|rsqrt|sqrt|set_x|set_xf))\s*\(')


def split_args(text, start):
    """text[start] is just past '('; return (args, end index past ')')"""
    depth = 1
    i = start
    cur = ''
    args = []
    while i < len(text) and depth:
        c = text[i]
        if c in '([':
            depth += 1
            cur += c
        elif c in ')]':
            depth -= 1
            if depth:
                cur += c
        elif c == ',' and depth == 1:
            args.append(cur.strip())
            cur = ''
        else:
            cur += c
        i += 1
    args.append(cur.strip())
    return args, i


def val(a):
    a = a.strip()
    if a in CONST:
        return CONST[a]
    try:
        return int(a, 0)
    except ValueError:
        # expressions like (P4_VU_X | P4_VU_Y)
        try:
            return eval(a, {'__builtins__': {}}, dict(CONST))
        except Exception:
            return None


# (reads, writes) as functions of args: s=source regs, d=dest
PROV = {r: 15 for r in range(1, 9)}
PROV.update({9: 14, 10: 14, 11: 14, 12: 14, 13: 15, 32: 14})

IGN = {'if', 'while', 'for', 'switch', 'sizeof', 'return', '__typeof__', '__builtin_memset', '__builtin_memcpy', 'do', 'else', 'typeof',
       '__asm__', 'asm', 'case', 'defined'}


def lanes_of(mask):
    return mask & 15


def reads_writes(op, a):
    v = [val(x) for x in a]
    R, W = [], []
    if op in ('mul', 'add', 'sub', 'madd', 'msub'):
        dst, mask, s, t, bc = v
        R += [(s, mask), (t, mask if bc in (None, -1) else (8 >> bc))]
        if op in ('madd', 'msub'):
            R.append((32, mask))
        W.append((dst, mask))
    elif op in ('mulq', 'move', 'itof', 'ftoi'):
        dst, mask, s = v
        R.append((s, mask)); W.append((dst, mask))
    elif op == 'opmula':
        R += [(v[0], 15), (v[1], 15)]; W.append((32, 14))
    elif op == 'opmsub':
        R += [(v[1], 15), (v[2], 15), (32, 14)]; W.append((v[0], 14))
    elif op in ('lqc2', 'qmtc2', 'set_x', 'set_xf'):
        W.append((v[0], 15 if op in ('lqc2', 'qmtc2') else 8))
    elif op in ('sqc2', 'qmfc2'):
        R.append((v[1], 15))
    elif op == 'rsqrt':
        fs, fbc, ft, tbc = v
        R += [(fs, 8 >> fbc if fbc is not None and fbc >= 0 else 8), (ft, 8 >> tbc if tbc is not None and tbc >= 0 else 8)]
    elif op == 'sqrt':
        R.append((v[0], 8 >> v[1] if v[1] is not None and v[1] >= 0 else 8))
    return R, W


def collapse_macros(text):
    """#define NAME(args) body, with continuation lines -> {name: body}"""
    macros = {}
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r'\s*#\s*define\s+(\w+)(\([^)]*\))?\s*(.*)$', ln)
        if m:
            body = m.group(3)
            while body.rstrip().endswith('\\') and i + 1 < len(lines):
                body = body.rstrip()[:-1] + ' ' + lines[i + 1]
                i += 1
            macros[m.group(1)] = body
        i += 1
    return macros


def functions(text):
    """yield (name, body) of top-level brace blocks"""
    # drop preprocessor lines (macros collected separately)
    out = []
    depth = 0
    start = None
    head = ''
    i = 0
    n = len(text)
    last_stmt_end = 0
    while i < n:
        c = text[i]
        if c == '{':
            if depth == 0:
                start = i
                head = text[last_stmt_end:i].strip().split('\n')[-1][:80]
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0 and start is not None:
                out.append((head, text[start:i + 1]))
                last_stmt_end = i + 1
                start = None
        elif c == ';' and depth == 0:
            last_stmt_end = i + 1
        i += 1
    return out


def expand(body, macros):
    for _ in range(3):
        def sub(m):
            nm = m.group(1)
            if nm in macros and 'p4_vu0_' in macros[nm]:
                return ' ' + macros[nm] + ' '
            return m.group(0)
        body = re.sub(r'\b(\w+)\s*\(', lambda m: sub(m) if m.group(1) in macros else m.group(0), body)
    return body


def events_of(body, macros):
    """the helper calls ('h', (reads, writes)) and the other calls ('c', name) of a body, in text order"""
    body = expand(body, macros)
    events = []
    for m in CALL.finditer(body):
        op = m.group(1)[len('p4_vu0_'):]
        args, end = split_args(body, m.end())
        try:
            R, W = reads_writes(op, args)
        except Exception:
            continue
        events.append((m.start(), 'h', (R, W)))
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', body):
        nm = m.group(1)
        if nm in IGN or nm.startswith('p4_vu0_') or nm.startswith('p3a_') or nm.startswith('P4_'):
            continue
        events.append((m.start(), 'c', nm))
    # blocks: `do {` is a statement that always runs (the translated asm statements are wrapped in it); any other block is conditional or a loop body, and its writes cover nothing
    # after it closes
    inner = body[body.index('{') + 1:body.rindex('}')] if '{' in body and '}' in body else body
    off = len(body) - len(body.lstrip())
    base = body.index('{') + 1 if '{' in body else 0
    stack = []
    for m in re.finditer(r'[{}]', inner):
        if m.group(0) == '{':
            before = inner[:m.start()].rstrip()
            transparent = re.search(r'\bdo$', before) is not None
            stack.append(transparent)
            events.append((base + m.start(), 'b', ('+', transparent)))
        elif stack:
            events.append((base + m.start(), 'b', ('-', stack.pop())))
    events.sort(key=lambda e: e[0])
    return [(k, p) for _, k, p in events]


def splice(events, vufuncs, depth=0, stack=()):
    """a call of a function that is itself a straight sequence of VU0 helpers (the effect code's static inline helpers) is that sequence, not a clobber"""
    out = []
    for kind, pay in events:
        if kind == 'c' and pay in vufuncs and depth < 4 and pay not in stack:
            out += splice(vufuncs[pay], vufuncs, depth + 1, stack + (pay,))
        else:
            out.append((kind, pay))
    return out


def func_name(head):
    m = re.search(r'([A-Za-z_]\w*)\s*\([^()]*\)?\s*$', head)
    return m.group(1) if m else None


def analyse(name, events, report, path):
    if not any(k == 'h' for k, _ in events):
        return
    levels = [collections.defaultdict(int)]  # lanes written since the last call (or entry), per open conditional block
    since = collections.defaultdict(list)    # per register: the calls since its last write (since entry when it has none)
    for kind, pay in events:
        if kind == 'b':
            if pay[0] == '+':
                if not pay[1]:
                    levels.append(collections.defaultdict(int))
            elif not pay[1] and len(levels) > 1:
                levels.pop()   # the writes of a conditional block do not cover what follows it
            continue
        if kind == 'c':
            levels = [collections.defaultdict(int)] + [collections.defaultdict(int) for _ in levels[1:]]
            for r in PROV:
                since[r].append(pay)
            continue
        R, W = pay
        for r, mk in R:
            if r is None or mk is None:
                continue
            if r in PROV:
                cov = 0
                for lv in levels:
                    cov |= lv[r]
                bad = mk & PROV[r] & ~cov
                if bad:
                    names = sorted(set(since[r]))
                    report[(r, bad)].append((path, name, ('call:' + ','.join(names)) if names else 'entry'))
        for r, mk in W:
            if r is not None and mk is not None:
                levels[-1][r] |= mk
                if r in PROV:
                    since[r] = []


def main():
    macros = {}
    texts = {}
    for p in sys.argv[1:]:
        t = open(p, errors='ignore').read()
        texts[p] = t
        macros.update(collapse_macros(t))
    units = []   # (path, name, events)
    vufuncs = {}
    for p, t in texts.items():
        t2 = re.sub(r'(?m)^\s*#\s*define[^\n]*(\\\n[^\n]*)*\n', '\n', t)
        for nm, body in collapse_macros(t).items():
            if 'p4_vu0_' in body:
                units.append((p, '#define ' + nm, events_of('{' + body + '}', macros)))
        for head, body in functions(t2):
            ev = events_of(body, macros)
            units.append((p, head, ev))
            fn = func_name(head)
            if fn and any(k == 'h' for k, _ in ev):
                vufuncs[fn] = ev
    report = collections.defaultdict(list)
    for p, head, ev in units:
        analyse(head, splice(ev, vufuncs), report, p)
    by_reg = collections.defaultdict(lambda: collections.defaultdict(set))
    for (r, bad), lst in sorted(report.items()):
        for path, name, why in lst:
            by_reg[r][path.split('/')[-1] + ': ' + name].add((bad, why))
    for r in sorted(by_reg):
        print('== vf%s' % ('ACC' if r == 32 else r))
        for fn, ss in sorted(by_reg[r].items()):
            print('   ', fn[:110], sorted(ss))


if __name__ == '__main__':
    main()
