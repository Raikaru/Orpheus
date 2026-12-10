#!/usr/bin/env python3
"""audit_smallbuf.py: a small local char buffer that a printf-family / str* call fills from a string of unknown length (docs/p3/bug-classes.md, class 29).

  python tools/p3/audit_smallbuf.py --decomp decomp [--max 64] [--all]

The decomp sizes a local `char text[8]` to retail's frame (the compiled function must match), and retail's frame has room for the bytes a longer string writes past it: the next
slot is a dead register save of the caller (class 29, the hero-name message tags `itfMesCmdInsertHeroFamilyName` / `itfMesCmdInsertHeroGivenName` / `itfMesCmdInsertHeroFullName`: `sprintf(text, "%s", name)` with a 9-byte name into
`char text[8]`). The i386 frame puts a live word there (the caller's saved %esi: the text pointer of the message dispatcher). A regex over the decomp's C: every `char NAME[N]` (N <= --max)
whose uses in the rest of its function are `sprintf(NAME, fmt, ...)`, `strcpy(NAME, ...)`, `strcat(NAME, ...)` or `memcpy(NAME, ...)`, listed with the call. A row is a FINDING when a `%s` conversion
(or a strcpy / strcat) takes something that is not a string literal and the buffer is smaller than 0x30 (the largest name in the game's name tables: `DatNameWork.fullName`); `--all` lists every write.
A `%d` (or a named format) is not a FINDING: an s32 prints in at most 11 characters + NUL, and the printf formats behind names are `audit_nofmt.py`'s.
Exit status 0 (the listing is a worklist: every FINDING is either covered by a row of `config/mirror_fixes_late.txt` that enlarges the buffer, or read and explained in `docs/p3/bug-classes.md`).
"""
import argparse
import os
import re
import sys

DECL = re.compile(r'^[ \t]*(?:static[ \t]+)?char[ \t]+(\w+)\[(0x[0-9a-fA-F]+|\d+)\][ \t]*(?:=[^;]*)?;', re.M)
FUNC_END = re.compile(r'^\}', re.M)
CALL = re.compile(r'\b(sprintf|strcpy|strcat|memcpy|strncpy)[ \t]*\([ \t]*&?(\w+)\b([^;]*);')
CONV = re.compile(r'%[-+ #0]*\d*(?:\.\d+)?[hlL]?([a-zA-Z%])')


def args_of(rest):
    """the arguments after the destination, top-level commas only"""
    depth = 0
    cur = ''
    out = []
    instr = False
    i = 0
    s = rest.lstrip(', \t')
    while i < len(s):
        c = s[i]
        if instr:
            cur += c
            if c == '\\':
                i += 1
                cur += s[i:i + 1]
            elif c == '"':
                instr = False
        elif c == '"':
            instr = True
            cur += c
        elif c in '([{':
            depth += 1
            cur += c
        elif c in ')]}':
            if depth == 0:
                break
            depth -= 1
            cur += c
        elif c == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += c
        i += 1
    if cur.strip():
        out.append(cur.strip())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--decomp', default='decomp')
    ap.add_argument('--max', type=int, default=64)
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    root = os.path.join(a.decomp, 'src')
    nfind = nrows = 0
    for dp, _, fns in sorted(os.walk(root)):
        for fn in sorted(fns):
            if not fn.endswith('.c'):
                continue
            p = os.path.join(dp, fn)
            t = open(p, errors='replace').read().replace('\r\n', '\n')
            for m in DECL.finditer(t):
                name, size = m.group(1), int(m.group(2), 0)
                if size > a.max:
                    continue
                end = FUNC_END.search(t, m.end())
                body = t[m.end():end.start() if end else len(t)]
                for c in CALL.finditer(body):
                    if c.group(2) != name:
                        continue
                    fn_name, rest = c.group(1), c.group(3)
                    args = args_of(rest)
                    line = t.count('\n', 0, m.end() + c.start()) + 1
                    why = ''
                    if fn_name in ('strcpy', 'strcat'):
                        if args and not args[0].startswith('"'):
                            why = '%s of a non-literal' % fn_name
                    elif fn_name == 'sprintf' and args:
                        fmt = args[0]
                        if fmt.startswith('"'):
                            convs = CONV.findall(fmt[1:-1])
                            rest_args = args[1:]
                            for k, cv in enumerate(convs):
                                arg = rest_args[k] if k < len(rest_args) else '?'
                                if cv == 's' and not arg.startswith('"'):
                                    why = '%%s of %s' % arg
                    row = (os.path.relpath(p, root).replace('\\', '/'), line, name, size, fn_name + '(' + ', '.join(args[:3])[:90] + ')')
                    if why and size < 0x30:
                        nfind += 1
                        print('FINDING %s:%d char %s[%d]  %s  <- %s' % (row[0], row[1], row[2], row[3], row[4], why))
                    elif a.all:
                        nrows += 1
                        print('       %s:%d char %s[%d]  %s' % row)
    print('audit_smallbuf: %d finding(s)' % nfind, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
