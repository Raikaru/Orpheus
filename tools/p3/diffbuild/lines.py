#!/usr/bin/env python3
"""ub-lines.py REFTAG TAG ROUTE: first difference of the game's own printf lines (hex masked) of two runs."""
import os, re, sys
ref, tag, route = sys.argv[1:4]
def load(t):
    out = []; flip = None
    for l in open(os.path.join(os.environ.get("DIFFBUILD_EVIDENCE", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-evidence", "diffbuild")), 'remote-ub-%s-%s.out' % (t, route)), encoding='utf-8', errors='replace'):
        m = re.match(r'\[state flip=(\d+)', l)
        if m: flip = int(m.group(1)); continue
        if re.match(r'(p4pc|p4gl|p4diag|\[input_script\]|rrun|p3pc|p3nat|p4pc turbo)', l) or 'runtime error' in l or ': note: ' in l or l.startswith('/orpheus/'): continue
        l = re.sub(r'/orpheus/[\w-]+/gen', '/orpheus/X/gen', l.rstrip()); l = re.sub(r'0x[0-9a-fA-F]+', '0xH', l)
        out.append((flip, l))
    return out
a = load(ref); b = load(tag)
print(len(a), len(b))
n = min(len(a), len(b))
i = next((i for i in range(n) if a[i][1] != b[i][1]), None)
print('first differing game line', i)
if i is not None:
    for j in range(max(0, i - 8), i + 12):
        print(' ref', a[j][0], a[j][1][:130]); print(' new', b[j][0], b[j][1][:130])
