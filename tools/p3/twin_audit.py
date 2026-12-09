#!/usr/bin/env python3
"""Audit of the identical-twin map rows that are not unique by shape (`norm-exact-ambiguous`, `norm-exact-ambig-resolved`), by callee identity and call-site context.

    python tools/p3/twin_audit.py --p3-elf SLUS_216.21 --p4-elf SLUS_217.82 [--out tools/p3/data/twin_audit.tsv]

A twin row says: the Persona 4 function at P4 and the Persona 3 function at P3 have the same instructions once address fields are masked. 24-byte wrappers
(`addiu sp; sd ra; ld ra; j callee; addiu sp`), 16/32/48-byte getters and the like repeat by the hundred, so several P4 functions claim one P3 function
(119 Persona 3 functions share the 24-byte tail-call shape) and the map picked one by order. The identity of such a function is not in its own bytes; it is in
its context. Three independent kinds of evidence, each read off both executables:

  E1 call sites   an anchored caller pair (an exact, high-confidence, unique-claim twin of 32+ bytes) calls the P4 function at instruction i; the P3 caller
                  calls some function at the same instruction i. The P3 callee that the aligned call sites agree on is the twin (callee identity).
  E2 callees      every call / tail call inside the P4 function whose target is anchored must be the call the P3 function makes at the same position.
  E3 data         every address the P4 function forms that the anchored pairs map must be the address the P3 function forms at the same position; `li`
                  constants (addiu/ori from $zero) must be equal.

A row is `confirmed` when its P3 target has agreeing evidence and none against, `fixed` when the evidence selects exactly one other function of the same
shape class, `conflict` when evidence contradicts it and selects none, `unconfirmed` when there is no evidence (a function nothing anchored calls). Confirmed and
fixed rows become anchors for the next round (to a fixpoint).

The output is addresses only: p4 addr, size, method, claimed P3, verdict, audited P3 (the callee-identity answer, blank when none), evidence.
"""
import argparse
import collections
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_literals as al  # noqa: E402

DATA = al.DATA
LI_OPS = (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E)


def mask(w):
    op = w >> 26
    if op in LI_OPS and ((w >> 21) & 31) == 0:
        return w  # a constant, not an address
    if op in (0x0F, 0x09, 0x0D, 0x08, 0x0A, 0x0B, 0x0C, 0x0E, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17, 1) or op in al.LOADS:
        return w & 0xFFFF0000
    if op in (2, 3):
        return w & 0xFC000000
    return w


def shape(elf, a, n):
    h = hashlib.md5()
    for i in range(0, n, 4):
        w = elf.w(a + i)
        if w is None:
            break
        h.update(mask(w).to_bytes(4, "little"))
    return h.hexdigest()


def jals(elf, a, n):
    out = {}
    for i in range(0, n, 4):
        w = elf.w(a + i)
        if w is None:
            break
        if (w >> 26) in (2, 3):
            out[i // 4] = ((a + i) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
    return out


class Audit:
    def __init__(self, p3, p4):
        self.p3, self.p4 = p3, p4
        self.rows = [f for f in al.tsv(DATA / "twinmap.tsv")[1:] if len(f) >= 10]
        self.sizes3 = {int(f[0], 16): int(f[4]) for f in al.tsv(DATA / "function_state.tsv")[1:]}
        claims = collections.Counter(f[5] for f in self.rows if f[5])
        self.anchors = {int(f[0], 16): (int(f[5], 16), int(f[1])) for f in self.rows
                        if f[8] == "norm-exact" and f[9] == "high" and f[5] and int(f[1]) >= 32 and claims[f[5]] == 1 and f[1] == f[6]}
        self.amb = [(int(f[0], 16), int(f[5], 16) if f[5] else None, int(f[1]), f[8], f[9]) for f in self.rows
                    if f[8] in ("norm-exact-ambiguous", "norm-exact-ambig-resolved")]
        sizes = {n for _a, _g, n, _m, _c in self.amb}
        self.cls = collections.defaultdict(list)
        for a, n in self.sizes3.items():
            if n in sizes:
                self.cls[(n, shape(p3, a, n))].append(a)

    def tables(self):
        callv, datav = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
        for a4, (a3, n) in self.anchors.items():
            j4, j3 = jals(self.p4, a4, n), jals(self.p3, a3, n)
            for i, t4 in j4.items():
                if i in j3:
                    callv[t4][j3[i]] += 1
            b = {k: (v, kd) for k, _pc, v, kd in al.formed(self.p3, a3, a3 + n)}
            for k, _pc, v4, kd in al.formed(self.p4, a4, a4 + n):
                if k in b and b[k][1] == kd:
                    datav[v4][b[k][0]] += 1
        return callv, datav

    def evaluate(self, a4, g, n, datav):
        ag = dis = 0
        j4, j3 = jals(self.p4, a4, n), jals(self.p3, g, n)
        for i, t4 in j4.items():
            if t4 in self.anchors and i in j3:
                if j3[i] == self.anchors[t4][0]:
                    ag += 1
                else:
                    dis += 1
        for i in range(0, n, 4):
            w4, w3 = self.p4.w(a4 + i), self.p3.w(g + i)
            if w4 is None or w3 is None:
                break
            if (w4 >> 26) in LI_OPS and ((w4 >> 21) & 31) == 0 and w4 != w3:
                dis += 1
        b = {k: (v, kd) for k, _pc, v, kd in al.formed(self.p3, g, g + n)}
        for k, _pc, v4, kd in al.formed(self.p4, a4, a4 + n):
            c = datav.get(v4)
            if c and len(c) == 1 and k in b and b[k][1] == kd:
                if b[k][0] == next(iter(c)):
                    ag += 1
                else:
                    dis += 1
        return ag, dis

    def run(self):
        res = {}
        for _round in range(8):
            callv, datav = self.tables()
            changed = 0
            for a4, g, n, _meth, _conf in self.amb:
                if res.get(a4, ("",))[0] in ("confirmed", "fixed"):
                    continue
                cv = callv.get(a4, collections.Counter())
                cands = self.cls.get((n, shape(self.p4, a4, n)), [])
                e1 = cv.get(g, 0) if g else 0
                ag, dis = self.evaluate(a4, g, n, datav) if g else (0, 0)
                ag, dis = ag + e1, dis + sum(v for t, v in cv.items() if t != g)
                if g and ag > 0 and dis == 0:
                    verdict = ("confirmed", g, "E1=%d E2/E3=%d" % (e1, ag - e1))
                else:
                    verdict = None
                    if dis > 0 or not g:
                        best = []
                        for c in cands:
                            x, y = self.evaluate(a4, c, n, datav)
                            x += cv.get(c, 0)
                            y += sum(v for t, v in cv.items() if t != c)
                            if x > 0 and y == 0:
                                best.append((x, c))
                        best.sort(reverse=True)
                        if best and (len(best) == 1 or best[0][0] > best[1][0]):
                            verdict = ("confirmed" if best[0][1] == g else "fixed", best[0][1], "E=%d" % best[0][0])
                        elif dis > 0:
                            verdict = ("conflict", g, "agree=%d disagree=%d class=%d" % (ag, dis, len(cands)))
                    verdict = verdict or ("unconfirmed", g, "class=%d" % len(cands))
                res[a4] = verdict
                if verdict[0] in ("confirmed", "fixed"):
                    self.anchors[a4] = (verdict[1], n)
                    changed += 1
            if not changed:
                break
        callv, _ = self.tables()
        return res, callv


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--p3-elf", required=True)
    ap.add_argument("--p4-elf", required=True)
    ap.add_argument("--out", default=str(DATA / "twin_audit.tsv"))
    a = ap.parse_args()
    t = Audit(al.Elf(a.p3_elf, al.P3_GP), al.Elf(a.p4_elf, al.P4_GP))
    res, callv = t.run()
    lines = ["# Twin-map rows that are not unique by shape, audited by callee identity and call-site context (tools/p3/twin_audit.py; addresses only).",
             "# p4addr\tsize\tmethod\tclaimed_p3\tverdict\taudited_p3\tevidence",
             "# audited_p3: the P3 function the evidence selects (confirmed/fixed), else blank. For `conflict` rows `callsite_p3` below is what the aligned call sites of anchored callers call."]
    counts = collections.Counter()
    for a4, g, n, meth, _conf in sorted(t.amb):
        v, tgt, ev = res[a4]
        counts[(meth, v)] += 1
        audited = "%08x" % tgt if v in ("confirmed", "fixed") and tgt else ""
        site = ""
        cv = callv.get(a4)
        if cv and v in ("conflict", "unconfirmed"):
            top = cv.most_common(1)[0]
            site = " callsite_p3=%08x(%d)" % top
        lines.append("%08x\t%d\t%s\t%s\t%s\t%s\t%s%s" % (a4, n, meth, "%08x" % g if g else "", v, audited, ev, site))
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for k, v in sorted(counts.items()):
        print("%-28s %-12s %d" % (k[0], k[1], v), file=sys.stderr)


if __name__ == "__main__":
    main()
