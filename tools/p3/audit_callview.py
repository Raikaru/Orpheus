#!/usr/bin/env python3
"""Calls whose declared shape is not the shape of the function they reach (the classes: float/pointer argument order, u64 read as two stack slots, arguments dropped,
result class, struct return, a float promoted to double through a K&R declaration).

On MIPS an argument is a register of its class (a0.. for integers and pointers, f12.. for floats, one register for a u64), so the spelling of a call and of its definition may
differ in order and width and still be the same call. On the i386 host every argument is a stack word in declaration order: a call compiled against one spelling and a function
compiled against another read different words. The call site's view is the callee's declaration in scope in that unit (a prototype, or a K&R `()` that promotes floats to
double); the callee's view is its definition. This lists every direct call in the mirror and the port whose view differs from a definition of the same retail address in a way
the callee can see:

  ORDER   same words, other order (a float spelled first in one, last in the other)
  WIDTH   a 64-bit parameter on one side and 32-bit ones on the other (a u64 takes two stack slots)
  FEWER   the call pushes fewer words than the definition reads, and the definition reads the missing ones
  RET     the call reads a result class (eax / st(0) / none) that the definition does not leave
  SRET    a struct returned by value on one side only (i386 sret: the callee pops the hidden pointer)
  RETW    a narrow result (u8, s16, bool: the rest of eax is undefined on i386) that the caller's declaration reads as a full int
  KNRF    a float promoted to double by a K&R declaration (the definition reads four bytes of the eight)

    python tools/p3/audit_callview.py --abi <build>/abi [--class ORDER,WIDTH,...] [--limit N] [--tsv out.tsv]
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abi_lib as L  # noqa: E402


def order_of(pushed_k, expect_k):
    """ORDER / WIDTH / None: the call's words against the first words of a parameter list whose later parameters it does not read (a variadic definition's fixed part, a committed class
    string): the same words in another order (a float first where the definition has it after), a 64-bit word on one side only"""
    pw, ew = L.words_tagged(pushed_k[:len(expect_k)]), L.words_tagged(expect_k)
    if len(pw) < len(ew):
        return None                          # fewer words: FEWER's, where the definition says whether it reads them
    ok, why = L.word_compat(pw, ew)
    if ok:
        return None
    if sorted(x[0] for x in pw) == sorted(x[0] for x in ew[:len(pw)]):
        return "ORDER"
    return "WIDTH" if any(k in ("q", "d") for k in pushed_k + expect_k) else "ORDER"


def classify(call, dfn):
    """the defect classes of one call against one definition (empty: consistent)"""
    out = []
    if dfn["variadic"]:
        # `evtMenuDrawText(s32 x, s32 y, f32 depth, s32 style, const char *format, ...)` called through `(f32 depth, int w, int h, int unused, void *data, ...)`: only the fixed
        # parameters are comparable, but their order is exactly what the host reads differently
        if dfn["proto"]:
            o = order_of([a[0] for a in call["args"]], dfn["params"])
            if o:
                out.append(o)
        return out
    pushed_k = [a[0] for a in call["args"]]
    expect_k = dfn["params"]
    pushed, expect = L.stack_words(pushed_k), L.stack_words(expect_k)
    # result class
    cr = L.rclass(call["res"]) if call["res"] else None
    dr = L.rclass(dfn["ret"])
    if cr is not None and call["used"] != 0 and cr != dr and not (cr == "v" and dr != "v"):
        if (cr, dr) != ("i", "v") or call["used"] == 1:
            out.append("RET")
    if cr is not None and (cr == "s") != (dr == "s"):
        out.append("SRET")
    # a narrow result (u8, s16, bool) leaves the rest of eax undefined on i386; a caller whose view of the result is a full int reads that
    if (cr == "i" and dr == "i" and call.get("used") == 1 and dfn.get("retw") in (1, 2) and call.get("resw") == 4):
        out.append("RETW")
    if not dfn["proto"]:
        return out
    if call["proto"] is False:
        for a in call["args"]:
            if a[0] == "d" and a[1] == "f":
                out.append("KNRF")
                break
    used = dfn.get("used") or []
    pw, ew = L.words_tagged(pushed_k), L.words_tagged(expect_k)
    ok, why = L.word_compat(pw, ew)
    if ok:
        return out
    if why == "short":
        # the definition reads the missing words? (parameter index of the first missing word)
        first = len(pw)
        idx, w = 0, 0
        for i, k in enumerate(expect_k):
            n = len(L.words_tagged([k]))
            if w + n > first:
                idx = i
                break
            w += n
        if sorted(pw) == sorted(ew[:len(pw)]) and False:
            pass
        missing = range(idx, len(expect_k))
        if not used or any(used[i] for i in missing if i < len(used)):
            out.append("FEWER")
        return out
    if sorted(x[0] for x in pw) == sorted(x[0] for x in ew[:len(pw)]) and len(pw) >= len(ew):
        out.append("ORDER")
    elif any(k in ("q", "d") for k in pushed_k + expect_k):
        out.append("WIDTH")
    else:
        out.append("ORDER")
    return out


def retail_verdict(RC, caller, callee, call, dfn):
    """what retail does with the arguments the call leaves out: PASS (its own incoming argument is handed on), DEF (computed before the call), NONE (a clobbered register: the
    callee does not really read it), NOSITE (the caller's retail body has no call to the callee)"""
    sites = RC.sites(caller, callee)
    if not sites:
        return "NOSITE"
    ints = [k for k in dfn["params"] if k not in ("f", "d")]
    flts = [k for k in dfn["params"] if k in ("f", "d")]
    pi = len([k for k in (a[0] for a in call["args"]) if k not in ("f", "d")])
    pf = len([k for k in (a[0] for a in call["args"]) if k in ("f", "d")])
    used = dfn.get("used") or []
    res = set()
    for st in sites:
        stat = []
        ii = 0
        fi = 0
        for pidx, k in enumerate(dfn["params"]):
            isf = k in ("f", "d")
            idx = fi if isf else ii
            if isf:
                fi += 1
            else:
                ii += 1
            if idx >= (pf if isf else pi) and (not used or (pidx < len(used) and used[pidx])):
                stat.append((st["flts"] if isf else st["ints"]).get(idx, "none") + (":f%d" % idx if isf else ":a%d" % idx))
        res.add(",".join(stat) or "-")
    return "|".join(sorted(res))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abi", required=True)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--class", dest="cls", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tsv", default="")
    ap.add_argument("--unit-kind", default="mirror,port")
    ap.add_argument("--elf", default="", help="the retail executable: adds the verdict of the retail call site to every FEWER (PASS: retail hands its own argument on, DEF: retail computes it)")
    ap.add_argument("--sigs", default="", help="retail_sigs.tsv (default: tools/p3/data/retail_sigs.tsv): tags a FEWER `retail-reads-them` or `retail-ignores-them` (Izanagi 1690e024c6)")
    ap.add_argument("--no-canon", action="store_true", help="skip the classes of tools/p3/data/callee_arity.tsv as the definition of an address the mirror does not define (a clean-layer function, a native): "
                    "without them the call of an owned function (`FUN_004c31b0(180.0f, ...)` for RwMatrixRotate, the Velvet Room's first fusion) has nothing to be compared with and ORDER is silent")
    ap.add_argument("--retail-confirmed", action="store_true", help="drop the FEWER groups whose retail callee reads no more integer arguments than the call passes (the C definition declares more than retail reads)")
    a = ap.parse_args()
    RC = None
    if a.elf:
        RC = L.RetailCalls(a.elf)
    sigs_path = Path(a.sigs) if a.sigs else Path(L.ROOT) / "tools" / "p3" / "data" / "retail_sigs.tsv"
    RS = L.load_retail(sigs_path) if sigs_path.is_file() else {}
    F = L.Facts(a.abi, a.decomp)
    want = set(a.cls.split(",")) if a.cls else None
    kinds = set(a.unit_kind.split(","))
    found = collections.defaultdict(list)       # (callee addr, def name, class) -> calls
    canon = {}
    cp = Path(L.ROOT) / "tools" / "p3" / "data" / "callee_arity.tsv"
    if not a.no_canon and cp.is_file():
        for line in cp.read_text().splitlines():
            if line and not line.startswith("#"):
                ad, cs = line.split("\t")[:2]
                canon[int(ad, 16)] = ["f" if ch == "f" else "i" for ch in cs]
    for c in F.calls:
        if c["indirect"] or c["a"] is None or c["ukind"] not in kinds:
            continue
        if c["a"] in canon and not F.defs.get(c["a"]) and (want is None or "ORDER" in want) and all(x[0] in ("i", "f") for x in c["args"]):     # a struct or a 64-bit word is one class letter of the table
            o = order_of([x[0] for x in c["args"]], canon[c["a"]])
            if o == "ORDER":
                found[(c["a"], "callee_arity.tsv", "table", "ORDER")].append((c, {"name": "callee_arity.tsv", "file": "tools/p3/data/callee_arity.tsv", "line": 0, "params": canon[c["a"]], "ret": "i", "ukind": "table"}))
        for d in F.defs.get(c["a"], ()):
            if d["file"].endswith("p3pc_tables.c"):
                continue
            for cl in classify(c, d):
                if want is None or cl in want:
                    found[(c["a"], d["name"], d["ukind"], cl)].append((c, d))
    rows = sorted(found.items(), key=lambda kv: (kv[0][3], kv[0][0]))

    def retail_reads(addr, c):
        """True / False: does the retail callee read more integer arguments than the call passes (None: no retail row)"""
        r = RS.get(addr)
        if r is None:
            return None
        return r["ni"] > len([x for x in c["args"] if x[0] not in ("f", "d")])

    if a.retail_confirmed:
        rows = [(k, v) for k, v in rows if k[3] != "FEWER" or retail_reads(k[0], v[0][0]) is not False]
    cnt = collections.Counter(k[3] for k, _ in rows)
    if RS:
        cnt.update("FEWER-retail-ignores-them" for k, v in rows if k[3] == "FEWER" and retail_reads(k[0], v[0][0]) is False)
    print("callview: %d (callee, class) groups: %s; %d calls" % (len(rows), dict(cnt), sum(len(v) for _, v in rows)))
    out = open(a.tsv, "w") if a.tsv else None
    for (addr, dname, uk, cl), v in rows[: a.limit or None]:
        c, d = v[0]
        verdict = ""
        if RS and cl == "FEWER":
            rr = retail_reads(addr, c)
            verdict = "" if rr is None else " retail-reads-them" if rr else " retail-ignores-them"
        if RC is not None and cl == "FEWER" and c.get("ina"):
            verdict += " retail=" + retail_verdict(RC, int(c["ina"], 16), addr, c, d)
        line = "%-5s %08x %-30s [%s def %s:%d] calls=%d eg %s:%d in %s: pushed=%s def=%s ret(call/def)=%s/%s view=%s" % (
            cl, addr, dname, uk, F.short(d["file"]), d["line"], len(v), F.short(c["file"]), c["line"], c["in"],
            "".join(x[0] for x in c["args"]) or "-", "".join(d["params"]) or "-", c["res"], d["ret"], "".join(c["cparams"] or []) if c["proto"] else "knr") + verdict
        print(line)
        if out:
            out.write(line + "\n")


if __name__ == "__main__":
    main()
