"""Persona 3 FES mirror passes and unit configuration (imported by tools/gen_port.py).

Izanagi's generator was written for the Persona 4 decomp; the passes here are what the Persona 3 decomp
(Megami-Decomps/p3fes-decomp, MWCC 3.0.1 b210, `// FUN_<ADDR>` markers like P4) needs on top of its generic ones.
The measurements behind them are in docs/p3/M1-REPORT.md.

  port_source_p3   MWCC `#pragma push/pop` -> `#pragma pack(push/pop)`, `(*f)(...)` function-pointer declarators,
                   signed `mode(TI)` typedefs, raw newlines in asm literals
  flatten_unity    a unit's `#include "../src/x.c"` parts are pasted in place (the passes treat every .c as a unit)
  shim_asm         GNU inline asm (VU0/MMI/COP2, EE hardware) cannot run on x86: `sqrt.s` becomes the EE square root
                   (p4pc_ee_sqrt), every other asm statement becomes P3_ASM_UNSUPPORTED() (a trap instruction that
                   keeps the C parseable), and a marked function that contains one is cut down to its prototype so the
                   address is a logged trap (or an override takes it)
  strip_unverified_vendor
                   vendor units (RenderWare, CRI, SCE, libc) hold Ghidra-style drafts next to byte-matched C: only the
                   byte-matched C is compiled; every other function becomes a trap, an override or a P4 stand-in
  unit_flags_p3    per-unit clang flags from the decomp's config/cflags.txt
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "p3"))
import asm_vu  # noqa: E402  (tools/p3/asm_vu.py: the VU0 asm statements as C)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "p3" / "data"

# Vendor units: everything that is not Atlus game code (RenderWare, CRI/Sofdec, the SCE SDK, libc/libgcc, crt0).
VENDOR_PREFIXES = ("src/cri/", "src/rw/", "src/sce/", "src/lib/")
VENDOR_FILES = ("src/libc_core.c", "src/libcdvd.c", "src/crt0.c", "src/_divdi3.c", "src/_moddi3.c")


def is_vendor_unit(unit):
    return unit.startswith(VENDOR_PREFIXES) or unit in VENDOR_FILES


# ---------------------------------------------------------------- source rewrites at mirror_tree time

TI_SIGNED_RE = re.compile(r"typedef\s+(?:unsigned\s+)?int\s+(\w+)\s+__attribute__\(\(mode\(TI\)\)\);")
FNPTR_VARARGS_RE = re.compile(r"(\(\s*\*\s*\w*\s*(?:\[[^\]]*\]\s*)*\))\s*\(\s*\.\.\.\s*\)")
PRAGMA_PUSH_RE = re.compile(r"^([ \t]*)#[ \t]*pragma[ \t]+push[ \t]*(?=\r?$)", re.M)
PRAGMA_POP_RE = re.compile(r"^([ \t]*)#[ \t]*pragma[ \t]+pop[ \t]*(?=\r?$)", re.M)


INLINE_DEF_RE = re.compile(r"^inline[ \t]+", re.M)
VOID_ARRAY_RE = re.compile(r"\b(extern[ \t]+(?:const[ \t]+)?)void([ \t]+\w+[ \t]*\[)")


def port_source_p3(text):
    """MWCC spellings clang rejects or reads differently (docs/p3/M1-REPORT.md "mirror passes")."""
    # `extern const void D_00678798[];` declares retail data of unknown element type: MWCC allows an array of void, clang does not
    # GNU89 `inline` (the units' -std=gnu89) emits an external definition in every unit that includes the header; MWCC's did not
    text = INLINE_DEF_RE.sub(r"static inline ", text)
    text = VOID_ARRAY_RE.sub(r"\1u8\2", text)
    text = TI_SIGNED_RE.sub(r"typedef P4_Q128 \1;", text)
    text = FNPTR_VARARGS_RE.sub(r"\1()", text)
    # MWCC's `#pragma push` saves the pragma state, so the `#pragma pack(4)` after it ends at the matching `#pragma pop`.
    # clang ignores `push`, and the pack leaked to the end of the file (7 sizeof assertions, 25 units).
    text = PRAGMA_PUSH_RE.sub(lambda m: m.group(1) + "#pragma pack(push)", text)
    text = PRAGMA_POP_RE.sub(lambda m: m.group(1) + "#pragma pack(pop)", text)
    return text


# ---------------------------------------------------------------- unity flattening

PART_INCLUDE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+"([^"]+\.(?:c|inc))"[ \t]*\r?$', re.M)


def flatten_unity(mirror):
    """Paste each `#include "x.c"` part into the unit that includes it (with #line markers, so diagnostics keep pointing at the
    part) and delete the part files. Returns (units flattened, parts removed). An `.inc` fragment that two units include
    (src/Graphics/Effect/eff_after_geometry.inc: the retail geometry-builder declarations of k_vpad.c and eff_after.c, gate 558) is
    pasted into each of them the same way: the prototype passes read declarations from the unit's own text, and the declarations
    were in k_vpad.c's text before the fragment existed."""
    mirror = Path(mirror)

    def resolve(name, includer):
        for base in (includer.parent, mirror / "src", mirror / "include"):
            cand = (base / name).resolve()
            if cand.is_file():
                return cand
        return None

    def read(path):
        return path.read_bytes().decode("utf-8", errors="surrogateescape").replace("\r\n", "\n")

    parts = set()
    files = sorted((mirror / "src").rglob("*.c"))
    for p in files:
        for m in PART_INCLUDE_RE.finditer(read(p)):
            part = resolve(m.group(1), p)
            if part is not None:
                parts.add(part)

    def expand(path, seen=()):
        text = read(path)
        out, pos = [], 0
        for m in PART_INCLUDE_RE.finditer(text):
            part = resolve(m.group(1), path)
            if part is None or part in seen:
                continue
            line = text.count("\n", 0, m.start()) + 1
            out.append(text[pos:m.start()])
            out.append('#line 1 "%s"\n' % part.relative_to(mirror).as_posix())
            out.append(expand(part, seen + (path,)))
            out.append('\n#line %d "%s"' % (line + 1, path.relative_to(mirror).as_posix()))
            pos = m.end()
        out.append(text[pos:])
        return "".join(out)

    flattened = 0
    for p in files:
        if p.resolve() in parts:
            continue
        if PART_INCLUDE_RE.search(read(p)):
            p.write_text(expand(p.resolve()), encoding="utf-8", errors="surrogateescape", newline="\n")
            flattened += 1
    for part in parts:
        part.unlink()
    return flattened, len(parts)


# ---------------------------------------------------------------- inline asm

ASM_TOKEN_RE = re.compile(r"\b(?:__asm__|__asm|asm)\b(?:\s*(?:volatile|__volatile__|__volatile)\b)*\s*\(")
SQRT_ASM_RE = re.compile(r'asm\s*\(\s*"sqrt\.s\s+%0,\s*%1"\s*:\s*"=f"\s*\(\s*(\w+)\s*\)\s*:\s*"f"\s*\(\s*(\w+)\s*\)\s*:\s*"cc"\s*\)')
ASM_SHIM = "P3_ASM_UNSUPPORTED()"
# MWCC compiles `syscall(n)` to the EE `syscall` instruction (the libkernl/Deci2 wrappers in the vendor units): the port's kernel serves them natively
SYSCALL_CALL_RE = re.compile(r"(?<![\w.])syscall\s*\(")


def _asm_statements(text):
    """(start, end) of every asm statement's expression (`asm ... ( ... )`), outside comments."""
    spans, pos = [], 0
    while True:
        m = ASM_TOKEN_RE.search(text, pos)
        if not m:
            return spans
        line_start = text.rfind("\n", 0, m.start()) + 1
        if "//" in text[line_start:m.start()] or text[line_start:m.start()].lstrip().startswith(("*", "/*")):
            pos = m.end()
            continue
        depth, i, quote = 1, m.end(), None
        while i < len(text) and depth:
            c = text[i]
            if quote:
                if c == "\\":
                    i += 1
                elif c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif text.startswith("/*", i):
                j = text.find("*/", i + 2)
                i = len(text) if j < 0 else j + 1
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            i += 1
        inner = text[m.end():i - 1].strip()
        before = text[:m.start()].rstrip()
        if 'volatile' not in m.group(0) and before[-1:] not in (';', '{', '}', '') and re.fullmatch(r'"[A-Za-z_.$][\w.$@]*"', inner):
            pos = i   # an asm label on a declarator (`extern void f(void) __asm__("func_00123456");`), not a statement
            continue
        spans.append((m.start(), i))
        pos = i


# ---- asm macros whose template takes a macro PARAMETER (`tail`, `operation`): expanded at the call sites, then translated -------------------------------------------------
# `#define EFFECT_VU_PACK_COLOR_RELOAD_V0(slot, out, tail) __asm__ volatile("lui ..." tail : "=r"(out), "=m"(slot) ...)` pastes the caller's string literals into the template, so the
# statement of the header is not a template the VU0 translator can read (it saw the identifier `tail`) and every function using the macro (`ParticleProjectVertices`, the particle strips
# of mdlEffect.c: the field's effect system) was cut down to a trap. At each call the arguments are substituted, which gives a plain asm statement.

_DEFINE_RE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)\(([^)]*)\)((?:[^\n]*\\\n)*[^\n]*)", re.M)


def _outside_strings(text):
    """text with the contents of string literals blanked (same length): to find identifiers that are not inside a literal."""
    out, quote, i = [], None, 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                out.append(" ")
                i += 1
                out.append(" ")
            elif c == quote:
                quote = None
                out.append(c)
            else:
                out.append(" ")
        else:
            if c in "\"'":
                quote = c
            out.append(c)
        i += 1
    return "".join(out)


def template_param_macros(headers_text):
    """{name: (params, body)} of the function-like macros whose asm statement uses one of their parameters as a bare token inside the template."""
    found = {}
    for m in _DEFINE_RE.finditer(headers_text):
        body = re.sub(r"\\\r?\n", " ", m.group(3))
        if not ASM_TOKEN_RE.search(body):
            continue
        params = [x.strip() for x in m.group(2).split(",") if x.strip()]
        blank = _outside_strings(body)
        tmpl_end = blank.find(":")
        tmpl = blank[:tmpl_end] if tmpl_end >= 0 else blank
        if any(re.search(r"(?<![\w.])" + re.escape(q) + r"(?![\w])", tmpl) for q in params):
            found[m.group(1)] = (params, body.strip())
    return found


def expand_template_param_macros(text, macros):
    """Replace every call `NAME(arg, ...)` of a macro of template_param_macros by its body with the arguments substituted; -> (text, calls expanded)."""
    count = 0
    for name, (params, body) in macros.items():
        call = re.compile(r"(?<![\w.])" + re.escape(name) + r"\s*\(")
        out, pos = [], 0
        for m in call.finditer(text):
            if m.start() < pos:
                continue
            line_start = text.rfind("\n", 0, m.start()) + 1
            if text[line_start:m.start()].lstrip().startswith(("#", "//", "*", "/*")):
                continue
            depth, i, quote, args, cur = 1, m.end(), None, [], []
            while i < len(text) and depth:
                c = text[i]
                if quote:
                    cur.append(c)
                    if c == "\\":
                        i += 1
                        cur.append(text[i])
                    elif c == quote:
                        quote = None
                elif c in "\"'":
                    quote = c
                    cur.append(c)
                elif c == "(":
                    depth += 1
                    cur.append(c)
                elif c == ")":
                    depth -= 1
                    if depth:
                        cur.append(c)
                elif c == "," and depth == 1:
                    args.append("".join(cur).strip())
                    cur = []
                else:
                    cur.append(c)
                i += 1
            if depth:
                continue
            args.append("".join(cur).strip())
            if len(args) != len(params):
                continue
            blank = _outside_strings(body)
            res, last = [], 0
            for t in re.finditer(r"[A-Za-z_]\w*", blank):
                if t.group(0) in params:
                    res.append(body[last:t.start()])
                    res.append(args[params.index(t.group(0))])
                    last = t.end()
            res.append(body[last:])
            out.append(text[pos:m.start()])
            out.append("".join(res))
            pos = i
            count += 1
        out.append(text[pos:])
        text = "".join(out)
    return text, count


def shim_asm_text(text):
    """-> (new text, count of shimmed statements)."""
    count = 0
    # the one asm the port can express: sqrt.s (rwSqrtMacro and the like)
    text, n = SQRT_ASM_RE.subn(lambda m: "%s = p4pc_ee_sqrt(%s)" % (m.group(1), m.group(2)), text)
    count += n
    out, pos = [], 0
    for start, end in _asm_statements(text):
        out.append(text[pos:start])
        m = ASM_TOKEN_RE.match(text, start)
        # VU0 macro-mode / MMI statements run on the VU0 model (tools/p3/asm_vu.py); anything else stays a trap
        body = re.sub(r"\\\r?\n", " ", text[m.end():end - 1]) if m else ""
        out.append((asm_vu.translate(body) if m else None) or ASM_SHIM)
        pos = end
        count += 1
    out.append(text[pos:])
    text = "".join(out)
    # `syscall(n)` (MWCC's EE syscall intrinsic) in an unmarked helper: the call becomes the shim too
    out, pos = [], 0
    for m in SYSCALL_CALL_RE.finditer(text):
        if m.start() < pos:
            continue
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        out.append(text[pos:m.start()])
        out.append(ASM_SHIM)
        pos = i
        count += 1
    out.append(text[pos:])
    return "".join(out), count


def shim_asm(mirror, strip_function):
    """Shim every inline asm statement in the mirror's src/ and include/ (phase 1), then cut the marked functions that contain one -- or
    call a macro whose body does (`PS2_SYSCALL(-0x1b)`), or call `syscall(n)` -- down to prototypes with `strip_function(text, pred)`
    (gen_port.strip_marked_functions): such a function must not compile, or its body would shadow the port's native of the same address.
    Returns (statements shimmed, functions stripped, files changed)."""
    statements = stripped = files = 0
    macros = set()
    sources = []
    headers_text = "".join(q.read_text(encoding="utf-8", errors="surrogateescape")
                            for q in sorted((Path(mirror) / "include").rglob("*.h")) if q.is_file())
    param_macros = template_param_macros(headers_text)
    define_re = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)((?:[^\n]*\\\n)*[^\n]*)", re.M)
    for tree in ("src", "include"):
        for p in sorted((Path(mirror) / tree).rglob("*")):
            if not p.is_file() or p.suffix not in (".c", ".h"):
                continue
            text = p.read_text(encoding="utf-8", errors="surrogateescape")
            if param_macros and p.suffix == ".c" and any(k in text for k in param_macros):
                expanded_text, k = expand_template_param_macros(text, param_macros)
                if k:
                    p.write_text(expanded_text, encoding="utf-8", errors="surrogateescape", newline="\n")
                    text = expanded_text
            if "asm" in text or "syscall" in text:
                new, n = shim_asm_text(text)
                if n:
                    p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
                    statements += n
                    files += 1
                text = new
            if ASM_SHIM in text:
                # a #define (with its continuation lines) whose body holds the shim names a macro that expands to unsupported asm
                for m in define_re.finditer(text):
                    if ASM_SHIM in m.group(2):
                        macros.add(m.group(1))
            if p.suffix == ".c":
                sources.append(p)
    call = None
    if macros:
        call = re.compile(r"(?<![\w.])(?:" + "|".join(sorted(map(re.escape, macros))) + r")\s*\(")
    for p in sources:
        text = p.read_text(encoding="utf-8", errors="surrogateescape")
        if "asm" not in text and "syscall" not in text and call is None:
            continue
        new, k = strip_function(text, lambda body: ASM_SHIM in body or SYSCALL_CALL_RE.search(body) or (call is not None and call.search(body)))
        if k:
            p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
            stripped += k
    return statements, stripped, files


# ---------------------------------------------------------------- function state (the decomp's progress census)

def read_function_state():
    """{addr: (group, kind, match)} from tools/p3/data/function_state.tsv."""
    out = {}
    for line in (DATA / "function_state.tsv").read_text().splitlines():
        if not line or line.startswith(("#", "addr\t")):
            continue
        addr, group, kind, match, _size, _file = (line.split("\t") + [""] * 6)[:6]
        out[int(addr, 16)] = (group, kind, match == "1")
    return out


# ---------------------------------------------------------------- unit flags

NON_MATCHING_UNIT_FLAG = "-DNON_MATCHING"
BASE_FLAGS = ["-std=gnu89", "-fno-builtin", "-ferror-limit=0", "-Wimplicit-function-declaration", "-Wimplicit-int",
              "-Wincompatible-pointer-types", "-I.", "-Iinclude", "-Isrc"]
OPT_RE = re.compile(r"^-O([0-4])(?:,p)?$")


def read_cflags(decomp):
    """decomp config/cflags.txt: [(path or dir/, [flags])]."""
    rows = []
    path = Path(decomp) / "config/cflags.txt"
    if not path.is_file():
        return rows
    for line in path.read_text().splitlines():
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        key, *flags = s.split(None, 1)
        flags = flags[0].split() if flags else []
        # `-inline auto` is an MWCC option pair
        out, i = [], 0
        while i < len(flags):
            if flags[i] == "-inline" and i + 1 < len(flags):
                i += 2
                continue
            out.append(flags[i])
            i += 1
        rows.append((key, out))
    return rows


# Per-unit defines: units that define the libc/libm functions the others call by name must not see the renames (include/p4pc/libc_rename.h),
# and two that call printf before including libc.h need its declaration first.
UNIT_DEFINES = {
    "src/libc_core.c": ["-DP3_NO_LIBC_RENAME=1"],
    "src/Main/Battle/Cmd/bse_main.c": ["-DP3_DECL_PRINTF=1"],
    "src/Main/Battle/Result/br_friend.c": ["-DP3_DECL_PRINTF=1"],
    "src/Camp/h_camp.c": ["-DP3_DECL_PRINTF=1"],
}
LIBC_DEFINING_PREFIXES = ("src/lib/",)


def unit_flags_p3(decomp, units):
    """{unit: clang flags (decomp-relative -I paths, not yet re-rooted)}."""
    rows = read_cflags(decomp)
    flags = {}
    for u in units:
        best = None
        for key, fl in rows:
            if key == u or (key.endswith("/") and u.startswith(key)):
                if best is None or len(key) > len(best[0]) or key == u:
                    best = (key, fl)
        extra = []
        opt = None
        for f in (best[1] if best else []):
            m = OPT_RE.match(f)
            if m:
                opt = "-O%d" % min(int(m.group(1)), 3)   # clang has no -O4
            else:
                extra.append(f)
        # An ee-gcc vendor unit names its own include roots (cflags.txt) and, as in the matching build, must not see the game's `include/`
        # first: its `cri_adxf.h` is not the game's. Those roots precede the default ones.
        roots = [f for f in extra if f.startswith("-I")]
        unit = [f for f in BASE_FLAGS if not (roots and f.startswith("-I"))] + roots + [f for f in BASE_FLAGS if roots and f.startswith("-I")]
        extra = [f for f in extra if not f.startswith("-I")] if roots else extra
        if not is_vendor_unit(u):
            unit.append(NON_MATCHING_UNIT_FLAG)   # the 3 guarded game drafts (docs/p3/M1-REPORT.md) are compiled
        if opt:
            unit.append(opt)
        unit += UNIT_DEFINES.get(u, [])
        if u.startswith(LIBC_DEFINING_PREFIXES):
            unit.append("-DP3_NO_LIBC_RENAME=1")
        flags[u] = unit + extra
    return flags


# ---------------------------------------------------------------- NON_MATCHING gates

_COND_OPEN = re.compile(r"^[ \t]*#[ \t]*(if|ifdef|ifndef)\b(.*)$")
_COND_ELSE = re.compile(r"^[ \t]*#[ \t]*else\b")
_COND_END = re.compile(r"^[ \t]*#[ \t]*endif\b")


def _non_matching_sense(kind, rest):
    """True: the branch after the opener is active when NON_MATCHING is defined; False: when it is not; None: not our gate."""
    rest = rest.strip()
    if kind == "ifdef" and rest.split("//")[0].strip() == "NON_MATCHING":
        return True
    if kind == "ifndef" and rest.split("//")[0].strip() == "NON_MATCHING":
        return False
    if kind == "if":
        r = re.sub(r"\s+", "", rest.split("//")[0])
        if r in ("defined(NON_MATCHING)", "definedNON_MATCHING"):
            return True
        if r in ("!defined(NON_MATCHING)", "!definedNON_MATCHING"):
            return False
    return None


def resolve_non_matching(text, defined):
    """Resolve `#ifdef NON_MATCHING ... #else ... #endif` gates the way the compiler would with NON_MATCHING defined or not,
    so the inactive branch (a Ghidra draft, or INCLUDE_ASM) is gone before the marker passes read the unit. Returns (text, gates)."""
    out, stack, gates = [], [], 0
    # stack entries: None (foreign conditional) or [active_now, in_else, sense]
    emitting = True

    def active():
        return all(e is None or e[0] for e in stack)

    for line in text.split("\n"):
        m = _COND_OPEN.match(line)
        if m:
            sense = _non_matching_sense(m.group(1), m.group(2))
            if sense is None:
                stack.append(None)
                if active():
                    out.append(line)
            else:
                stack.append([sense == defined, False, sense])
                gates += 1
            continue
        if _COND_ELSE.match(line) and stack:
            top = stack[-1]
            if top is None:
                if all(e is None or e[0] for e in stack[:-1]):
                    out.append(line)
            else:
                top[0] = not top[0]
                top[1] = True
            continue
        if _COND_END.match(line) and stack:
            top = stack.pop()
            if top is None and active():
                out.append(line)
            continue
        if active():
            out.append(line)
    if stack:
        raise ValueError("unbalanced conditionals")
    return "\n".join(out), gates


def resolve_non_matching_units(mirror, units):
    """Every compiled unit: first-party units take the NON_MATCHING branch (their drafts are the C the port runs), vendor units the other."""
    total = changed = 0
    for p in sorted((Path(mirror) / "src").rglob("*.c")):
        u = p.relative_to(mirror).as_posix()
        text = p.read_text(encoding="utf-8", errors="surrogateescape")
        if "NON_MATCHING" not in text:
            continue
        new, gates = resolve_non_matching(text, defined=not is_vendor_unit(u))
        total += gates
        if new != text:
            p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
            changed += 1
    return total, changed


# ---------------------------------------------------------------- the game's `main`

MAIN_CALL_RE = re.compile(r"(?<![\w.])main(?=\s*\()")
GAME_MAIN = "p3_retail_main"


def rename_game_main(mirror):
    """The retail `main` (src/Main/main.c, called by crt0's _start) shares its name with the host executable's entry point: rename the
    decomp's to p3_retail_main in the mirror (definition, header, crt0's declaration). Returns the number of files edited."""
    changed = 0
    for tree in ("src", "include"):
        for p in sorted((Path(mirror) / tree).rglob("*")):
            if not p.is_file() or p.suffix not in (".c", ".h"):
                continue
            text = p.read_text(encoding="utf-8", errors="surrogateescape")
            if "main" not in text:
                continue
            new = MAIN_CALL_RE.sub(GAME_MAIN, text)
            if new != text:
                p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
                changed += 1
    return changed


# ---------------------------------------------------------------- `extern code NAME;` that is also called

CODE_EXTERN_RE = re.compile(r"^extern[ \t]+code[ \t]+((?:func|FUN)_[0-9A-Fa-f]{8})[ \t]*;[ \t]*\n", re.M)


def drop_code_externs(mirror):
    """The Persona 3 decomp declares some functions as data for taking their address (`extern code func_004c3c30;`, `code` being a function
    pointer type) and also calls them. The mirror's typed prototype for the callee then conflicts with the data declaration: drop the
    data declaration where the name is called in the same unit. Returns the number of lines dropped."""
    dropped = 0
    for p in sorted((Path(mirror) / "src").rglob("*.c")):
        text = p.read_text(encoding="utf-8", errors="surrogateescape")
        if "extern code " not in text:
            continue
        def sub(m):
            nonlocal dropped
            name = m.group(1)
            if re.search(r"(?<![A-Za-z0-9_])" + name + r"[ \t]*\(", text):
                dropped += 1
                return ""
            return m.group(0)
        new = CODE_EXTERN_RE.sub(sub, text)
        if new != text:
            p.write_text(new, encoding="utf-8", errors="surrogateescape", newline="\n")
    return dropped


# ---------------------------------------------------------------- named retail data

NAMED_DEF_RE = re.compile(
    r"^(?P<type>(?:const[ \t]+|volatile[ \t]+|unsigned[ \t]+|signed[ \t]+)*[A-Za-z_][\w \t\*]*?[ \t\*])(?P<name>[A-Za-z_]\w*)"
    r"(?P<dims>(?:\[[^\]]*\])*)[ \t]*(?P<init>=)?")
NAMED_SKIP = ("extern ", "typedef ", "static ", "return ", "struct ", "enum ", "union ", "#", "INCLUDE_ASM")
# `struct RwTexture *sFadeDayTmx;` on one line is a variable definition, not a type definition (the generic pattern above would take `RwTexture` for the name): `struct T {` (a
# block, or no declarator) stays skipped (class 28)
NAMED_TAGGED_RE = re.compile(r"^(?P<type>(?:struct|enum|union)[ \t]+\w+[ \t\*]+)(?P<name>[A-Za-z_]\w*)(?P<dims>(?:\[[^\]]*\])*)[ \t]*(?P<init>=[^;{]*)?;(?:[ \t]*(?://.*|/\*.*\*/))?[ \t]*$")


def externalize_named_data(mirror, data):
    """Persona 3: the decomp defines some retail data under its real name (`RwGlobals rwGlobals;`, `Battle *gBtl;`) and the matching build's link script puts it at its
    retail address (config/symbol_addrs.txt). The host link would give it host storage that no address-named access (the P4 RenderWare library's `D_00960070`, the
    platform layer's P4_G32(0x...), retail asm) sees. A top-level definition of a name the symbol table places as data in the retail image becomes an `extern`: the
    storage is the retail image (initial values included) and the tables step gives the name its absolute address. `data` is {name: address}.
    Returns (definitions made extern, files changed)."""
    count = files = 0
    for path in sorted((Path(mirror) / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if not any(n in text for n in data):
            continue
        out, changed = [], 0
        lines = text.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            m = NAMED_DEF_RE.match(line) if line[:1].isalpha() and not line.startswith(NAMED_SKIP) else NAMED_TAGGED_RE.match(line) if line.startswith(("struct ", "enum ", "union ")) else None
            if m and m.group("name") in data and "(" not in re.sub(r"__attribute__\(\(.*?\)\)", "", line.split("//", 1)[0].split("=", 1)[0]):
                j, depth = i, 0
                while j < len(lines):
                    code = re.sub(r"//.*$", "", lines[j])
                    depth += code.count("{") - code.count("}")
                    if depth <= 0 and ";" in code:
                        break
                    j += 1
                if j < len(lines):
                    out.append("extern %s%s%s;   /* p3: retail data at 0x%08x (the image holds it) */" % (m.group("type"), m.group("name"), m.group("dims"), data[m.group("name")]))
                    changed += 1
                    i = j + 1
                    continue
            out.append(line)
            i += 1
        if changed:
            path.write_text("\n".join(out), encoding="utf-8", errors="surrogateescape")
            count += changed
            files += 1
    return count, files


from p3_views import apply_port0_views, forward_member_thunks, forward_retail_thunks, forward_thunk_arguments  # noqa: E402,F401  (the TSV-driven view pass and the thunk pass live in tools/p3_views.py)
from p3_placed import globalize_placed_statics  # noqa: E402,F401
from p3_narrow import widen_escaping_narrow_returns  # noqa: E402,F401  (narrow results that a function-pointer table or a wider declaration reads: class 20 of docs/p3/bug-classes.md)
