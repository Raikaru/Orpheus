"""dt_smallint.py A.bin B.bin [LIMIT]: the differing words that are small integers on both sides (counters / timers), grouped into runs, with the nearest decomp symbol: the audit of the 60 Hz mode (docs/p3/FRAMERATE.md): a counter that a task steps on every update shows as a small integer that differs between a run at 30 and a run at 60."""
import sys, struct, bisect, re
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ram_diff import load_symbols, sym, hostish, fl, BASE
a, b = sys.argv[1], sys.argv[2]
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 0x4000
da, db = open(a, 'rb').read(), open(b, 'rb').read()
n = min(len(da), len(db)) // 4
wa = struct.unpack('<%dI' % n, da[:n*4]); wb = struct.unpack('<%dI' % n, db[:n*4])
addrs, names = load_symbols(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'decomp', 'config', 'symbol_addrs.txt'))
out = []
for i in range(n):
    x, y = wa[i], wb[i]
    if x != y and x < lim and y < lim:
        out.append((BASE + 4*i, x, y))
print(len(out), 'small-int words differ')
for ad, x, y in out[:300]:
    print('%08x %-40s %6d %6d' % (ad, sym(addrs, names, ad), x, y))
