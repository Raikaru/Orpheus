"""heapwalk.py PORT_RAM_DUMP [RETAIL_STATE.p2s]: walk the EE malloc chunk list (heap from 0x009acc88) of a retail savestate (default $LOCKSTEP_DIR/states/tl1/f2000.p2s) and of a port RAM dump (P4PC_DUMP_RAM_AT) and compare the in-use chunk sizes. Needs an earlier batch's p2s.py (the retail oracle's tools: LOCKSTEP_DIR)."""
import os, sys, struct, collections
LS = os.environ.get("LOCKSTEP_DIR", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "lockstep"))   # the retail oracle's tools (p2s.py) and savestates: never in a repo
sys.path.insert(0, LS)
import p2s
def walk(ram, name):
    brk = ram.u32(0x0077f494)
    start = 0x009ACC80
    # first chunk: newlib aligns the break up to 8 and the chunk header is 8 bytes (prev_size, size): try both alignments
    best = None
    for c0 in (start + 8,):
        c = c0; n = 0; chunks = []
        while c < brk and n < 200000:
            sz = ram.u32(c + 4)
            size = sz & ~3
            if size < 16 or size > 0x1000000 or c + size > brk + 0x10:
                break
            chunks.append((c, size, sz & 1))
            c += size; n += 1
        if best is None or len(chunks) > len(best[1]): best = (c0, chunks, c)
    c0, chunks, end = best
    print('%s: brk %08x first chunk %08x walked %d chunks to %08x' % (name, brk, c0, len(chunks), end))
    # in-use: chunk i is in use iff chunk i+1 has PREV_INUSE (bit0 of its size)
    inuse = [chunks[i+1][2] == 1 for i in range(len(chunks)-1)]
    used = sum(chunks[i][1] for i in range(len(inuse)) if inuse[i]); free = sum(chunks[i][1] for i in range(len(inuse)) if not inuse[i])
    print('  in-use chunks %d (%d bytes), free chunks %d (%d bytes), heap span %d bytes' % (sum(inuse), used, len(inuse)-sum(inuse), free, end - c0))
    sizes = collections.Counter(chunks[i][1] for i in range(len(inuse)) if inuse[i])
    return chunks, inuse, sizes
if len(sys.argv) < 2:
    raise SystemExit(__doc__)
r = p2s.Ram.from_state(sys.argv[2] if len(sys.argv) > 2 else LS + '/states/tl1/f2000.p2s')
p = p2s.Ram.from_dump(sys.argv[1])
rc, ri, rs = walk(r, 'retail f2000')
pc, pi, ps = walk(p, 'port ' + sys.argv[1].split('/')[-1])
# multiset comparison of in-use sizes
allk = set(rs) | set(ps)
onlyr = {k: rs[k] - ps.get(k, 0) for k in allk if rs.get(k, 0) > ps.get(k, 0)}
onlyp = {k: ps[k] - rs.get(k, 0) for k in allk if ps.get(k, 0) > rs.get(k, 0)}
print('in-use chunk sizes only/more in retail: %d chunks (%d bytes); only/more in port: %d chunks (%d bytes)' % (sum(onlyr.values()), sum(k*v for k,v in onlyr.items()), sum(onlyp.values()), sum(k*v for k,v in onlyp.items())))
print('  retail extra (size:count) top:', sorted(onlyr.items(), key=lambda kv: -kv[0]*kv[1])[:12])
print('  port   extra (size:count) top:', sorted(onlyp.items(), key=lambda kv: -kv[0]*kv[1])[:12])
# first position where in-use size sequences differ
seqr = [rc[i][1] for i in range(len(ri)) if ri[i]]; seqp = [pc[i][1] for i in range(len(pi)) if pi[i]]
i = next((i for i in range(min(len(seqr), len(seqp))) if seqr[i] != seqp[i]), None)
print('in-use sequence: retail %d, port %d; first difference at index %s: retail %s port %s' % (len(seqr), len(seqp), i, seqr[i:i+6] if i is not None else '', seqp[i:i+6] if i is not None else ''))
print('first 12 chunks retail', rc[:12]); print('first 12 chunks port  ', pc[:12])
