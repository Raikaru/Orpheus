"""Shared loading for the ABI audits (tools/p3/audit_*.py): the facts of tools/p3/abi_facts.py, the retail shapes of tools/p3/retail_sigs.py, the symbol addresses of the
decomp and the signatures of the translated callers (overrides/)."""
import collections
import glob
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ADDR_NAME = re.compile(r"^(?:FUN|func)_([0-9a-fA-F]{8})")
SYM_SIZE = {}
SYM_RE = re.compile(r"\s*(\w+)\s*=\s*0x([0-9a-fA-F]+);\s*//\s*(.*)")


def load_symbols(decomp=None):
    """name -> (address, is_function) from the decomp's symbol lists and the port's own placement lists"""
    decomp = Path(decomp) if decomp else ROOT / "decomp"
    syms = {}
    SIZE_RE = re.compile(r"size:(0x[0-9a-fA-F]+|\d+)")
    for p in (decomp / "config" / "symbol_addrs.txt", decomp / "config" / "symbols_recovered.txt"):
        if p.is_file():
            for line in p.read_text(errors="replace").splitlines():
                m = SYM_RE.match(line)
                if m:
                    syms[m.group(1)] = (int(m.group(2), 16), "func" in m.group(3))
                    sm = SIZE_RE.search(m.group(3))
                    if sm:
                        SYM_SIZE[m.group(1)] = int(sm.group(1), 0)
    for name in ("port_symbols.txt", "port_symbols_manual.txt", "port_symbols_statics.txt"):
        p = ROOT / "config" / name
        if p.is_file():
            for line in p.read_text(errors="replace").splitlines():
                m = re.match(r"(\w+)\s+0x([0-9a-fA-F]+)\s+(\w+)", line)
                if m:
                    syms.setdefault(m.group(1), (int(m.group(2), 16), m.group(3) == "func"))
    return syms


def addr_of(name, syms):
    m = ADDR_NAME.match(name)
    if m:
        return int(m.group(1), 16)
    s = syms.get(name)
    if s and s[1]:
        return s[0]
    return None


def stack_words(kinds):
    """the stack words an argument list takes on i386: i (int/pointer) f d q (two words) sN (struct by value)"""
    out = []
    for k in kinds:
        if k in ("q", "d"):
            out += [k, k]
        elif k == "f":
            out.append("f")
        elif k == "v":
            pass
        elif k[0] == "s":
            out += ["s"] * ((int(k[1:]) + 3) // 4)
        else:
            out.append("i")
    return out


def rclass(k):
    """the register class of a result: v, f (st(0)), d (st(0)), s (memory), i (eax; q is edx:eax)"""
    if k in ("v", "f", "d"):
        return k
    if k[0] == "s":
        return "s"
    return "i"


class Facts:
    def __init__(self, abi_dir, decomp=None):
        self.syms = load_symbols(decomp)
        self.fns = []
        self.calls = []
        self.ptrs = []
        self.diags = []
        self.vars = []
        self.inits = []
        self.written = {}
        seen = set()
        for f in sorted(glob.glob(os.path.join(abi_dir, "*.json"))):
            d = json.load(open(f, encoding="utf-8"))
            kind = "mirror" if "/gen/decomp/" in d["unit"] else "p4rw" if "p4rw" in d["unit"] else "port"
            for x in d["fns"]:
                k = (x["name"], x["file"], x["line"], x["def"])
                if k in seen:
                    continue
                seen.add(k)
                x["ukind"] = kind
                x["unit"] = d["unit"]
                a = int(x["addr"], 16) if x.get("addr") else addr_of(x["name"], self.syms)
                x["a"] = a
                self.fns.append(x)
            for c in d["calls"]:
                c["unit"] = d["unit"]
                c["ukind"] = kind
                c["a"] = addr_of(c["callee"], self.syms) if c["callee"] else None
                self.calls.append(c)
            for x in d["ptrs"]:
                x["unit"] = d["unit"]
            self.ptrs += d["ptrs"]
            for x in d["diags"]:
                x["unit"] = d["unit"]
            self.diags += d["diags"]
            for x in d["vars"]:
                x["unit"] = d["unit"]
                x["ukind"] = kind
            self.vars += d["vars"]
            for k, v in d.get("written", {}).items():
                self.written[k] = self.written.get(k, "") + "".join(ch for ch in v if ch not in self.written.get(k, ""))
            for x in d.get("inits", ()):
                x["unit"] = d["unit"]
                self.inits.append(x)
        self.defs = collections.defaultdict(list)       # address -> definitions (mirror and port; the P4 library is separate)
        self.decls = collections.defaultdict(list)      # address -> declarations
        for x in self.fns:
            if x["a"] is None or x["ukind"] == "p4rw":
                continue
            (self.defs if x["def"] else self.decls)[x["a"]].append(x)

    def short(self, path):
        return path.split("/gen/decomp/")[-1].replace("/root/orp-sweep/src/", "")


def load_retail(path=None):
    path = Path(path) if path else ROOT / "tools" / "p3" / "data" / "retail_sigs.tsv"
    rs = {}
    for line in path.read_text().splitlines():
        if line.startswith(("#", "addr")):
            continue
        f = line.split("\t")
        rs[int(f[0], 16)] = dict(size=int(f[1]), ni=int(f[2]), nf=int(f[3]), ptr=int(f[4]), wide=int(f[5]), ret=f[6], rv=int(f[7]), rf=int(f[8]),
                                 th=int(f[9]), nc=int(f[10]), fp=int(f[11]), rsrc=f[12] if len(f) > 12 else "",
                                 rvt=int(f[13]) if len(f) > 13 else int(f[7]) + int(f[8]), fpt=int(f[14]) if len(f) > 14 else int(f[11]),
                                 thby=[int(x, 16) for x in f[15].split(",") if x != "-"] if len(f) > 15 else [])
    return rs


EXTERN_RE = re.compile(r'extern\s+(\w[\w \*]*?)\s*\bp3c_([0-9a-f]{8})\(([^)]*)\)\s*__asm__')


def ctype_kind(t):
    t = t.strip()
    if "*" in t:
        return "i"
    t = t.replace("const", "").strip()
    if t in ("float",):
        return "f"
    if t in ("double",):
        return "d"
    if t in ("void",):
        return "v"
    if t in ("int64_t", "uint64_t", "long long", "unsigned long long"):
        return "q"
    return "i"


def load_override_externs(root=None):
    """address -> [(override file, return kind, [param kinds])]: how a translated function calls each callee (include/p4pc: ints first, then floats)"""
    root = Path(root) if root else ROOT
    out = collections.defaultdict(list)
    for fn in sorted(glob.glob(str(root / "overrides" / "*.c"))):
        t = Path(fn).read_text(errors="replace")
        for m in EXTERN_RE.finditer(t):
            plist = m.group(3).strip()
            params = [] if plist in ("", "void") else [ctype_kind(p) for p in plist.split(",")]
            out[int(m.group(2), 16)].append((os.path.basename(fn), ctype_kind(m.group(1)), params))
    return out


def word_compat(pushed, expect):
    """(ok, reason): can a callee that reads the stack words `expect` take the caller's `pushed` ones. A 64-bit integer is two words, the low one is what a 32-bit reader of the
    same argument sees; everything else must agree in class (an int read as a float, the high half of a u64 read as an int, ...)."""
    for i, e in enumerate(expect):
        if i >= len(pushed):
            return False, "short"
        p = pushed[i]
        if e == p:
            continue
        if e == "i" and p == "q0":
            continue
        return False, "kind"
    return True, ""


def words_tagged(kinds):
    """stack words with q split into q0 (low) / q1 (high), d into d0/d1"""
    out = []
    for k in kinds:
        if k == "q":
            out += ["q0", "q1"]
        elif k == "d":
            out += ["d0", "d1"]
        elif k == "f":
            out.append("f")
        elif k == "v":
            pass
        elif k[0] == "s":
            out += ["s"] * ((int(k[1:]) + 3) // 4)
        else:
            out.append("i")
    return out


class RetailCalls:
    """The retail side of a call: what the instructions do with the argument registers at each `jal` of a caller to a callee (needs the executable)."""

    def __init__(self, elf):
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        import mips2c_ee as M
        import retail_sigs as RS
        self.M = M
        self.word = M.load_elf(elf)
        self.tr = RS.Sigs(self.word)
        sizes = M.function_sizes()
        starts = set(sizes)
        fp = ROOT / "config" / "retail_fnptr_starts.txt"
        if fp.is_file():
            starts |= {int(x, 16) for x in fp.read_text().split() if re.fullmatch(r"[0-9a-fA-F]{8}", x)}
        self.order = sorted(starts)
        self.sizes = sizes
        self._fn = {}

    def fn(self, addr):
        f = self._fn.get(addr)
        if f is None:
            import bisect
            k = bisect.bisect_right(self.order, addr)
            nxt = self.order[k] if k < len(self.order) else addr + 4
            end = addr + self.sizes[addr] if addr in self.sizes else nxt
            end = min(end, nxt) if nxt > addr else end
            f = self.M.Fn(addr, end, "f", None, None)
            self.tr.read(f)
            self._fn[addr] = f
        return f

    def sites(self, caller, callee):
        """[{pc, ints: {arg index: 'def'|'ent'|'both'|'none'}, flts: {...}}] for each jal/tail j of `caller` to `callee`"""
        M = self.M
        fn = self.fn(caller)
        out = []
        reach = None
        for k, i in enumerate(fn.ins):
            if not ((i.mn == "jal" and i.tgt == callee) or (i.mn == "j" and i.tgt == callee and self.tr.index(fn, i.tgt) is None)):
                continue
            if reach is None:
                reach = self.tr.reaching(fn)
            if k + 1 >= len(fn.ins):
                continue
            st = reach[k + 1] or {}
            ints, flts = {}, {}
            for idx, r in enumerate(M.ARG_INT):
                d = st.get(r, frozenset())
                ints[idx] = "none" if not d else "ent" if d == {-1} else "both" if -1 in d else "def"
            for idx, r in enumerate(M.ARG_F):
                d = st.get(("f", r), frozenset())
                flts[idx] = "none" if not d else "ent" if d == {-1} else "both" if -1 in d else "def"
            out.append({"pc": i.pc, "ints": ints, "flts": flts})
        return out

    def calls_in(self, caller):
        fn = self.fn(caller)
        return [i.tgt for i in fn.ins if i.mn == "jal"] + [i.tgt for i in fn.ins if i.mn == "j" and self.tr.index(fn, i.tgt) is None]


def load_fnptr_words(path=None):
    """word address -> function address, from config/retail_fnptr_words.txt"""
    path = Path(path) if path else ROOT / "config" / "retail_fnptr_words.txt"
    out = {}
    for line in path.read_text().splitlines():
        f = line.split()
        if len(f) == 2 and re.fullmatch(r"[0-9a-f]{8}", f[0]) and re.fullmatch(r"[0-9a-f]{8}", f[1]):
            out[int(f[0], 16)] = int(f[1], 16)
    return out


DATA_LO, DATA_HI = 0x5A2000, 0x9ACC80      # the retail image's data (everything above the code) and its end


def data_refs(M, fn, gp):
    """the data addresses a retail function forms or touches: lui/addiu/ori pairs and gp-relative accesses (a linear constant propagation: a register keeps its constant until
    the next instruction that writes it; control flow is ignored, which over-reports an address and never invents one a pair does not spell)."""
    const = {}
    out = set()
    LOADS_STORES = set(M.LOADS) | set(M.STORES) | {"lwc1", "swc1", "ldl", "ldr", "sdl", "sdr"}
    for i in fn.ins:
        m = i.mn
        if m == "lui":
            const[i.rt] = (i.uimm << 16) & 0xFFFFFFFF
            continue
        if m in ("addiu", "ori", "daddiu"):
            base = gp if i.rs == 28 else const.get(i.rs)
            if base is not None and i.rs != 0:
                v = ((base + i.imm) & 0xFFFFFFFF) if m != "ori" else (base | i.uimm)
                const[i.rt] = v
                if DATA_LO <= v < DATA_HI:
                    out.add(v)
                continue
            const.pop(i.rt, None)
            continue
        if m in LOADS_STORES:
            base = gp if i.rs == 28 else const.get(i.rs)
            if base is not None:
                v = (base + i.imm) & 0xFFFFFFFF
                if DATA_LO <= v < DATA_HI:
                    out.add(v)
            if m in M.LOADS or m == "lwc1":
                const.pop(i.rt, None) if m != "lwc1" else None
            continue
        gd, _, _, _ = M.regs(i)
        for r in gd:
            const.pop(r, None)
    return out
