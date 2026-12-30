#!/usr/bin/env python3
"""The 64-bit rewriter's layout checks come from the i386 compiler's record dump (tools/port64/gptr_rewrite.py, oracle_layouts). A record that
is not in the dump gets no check. clang lays no further record out after an error, and a failed dump used to pass in silence: v0.4.0's Android
build lost the records of 15 units that way. For the i386 oracle of each 64-bit target:
  - a decomp int/pointer mix (newer clang: an error by default) does not end the dump, and no record is lost;
  - a dump that fails stops the rewriter;
  - a dump that cannot be read in full stops the rewriter;
  - so does a dump with no record at all, and one whose field lines alone are in another form (the probe record, gptr_rewrite.PROBE);
  - the rewriter checks a struct that has no tag, only a typedef's name (the dump knows it by that name alone).
  layout_oracle_test.py [--clang CC | --cache CMakeCache.txt]     (--cache: the clang that build's rewriter runs, P4_CLANG)"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "port64"))   # tools/port64/
import gptr_rewrite as gr  # noqa: E402

# the 64-bit target of each oracle's build
TARGET64 = {
    "linux-x64": ["--target=x86_64-linux-gnu"],
    "windows-x64": ["--target=x86_64-w64-mingw32", "-mno-ms-bitfields"],
    "android-arm64": ["--target=aarch64-none-linux-android24"],
}
TARGETS = {
    "linux-x64": ["--target=i386-linux-gnu"],
    "windows-x64": ["--target=i686-w64-mingw32", "-mno-ms-bitfields"],
    "android-arm64": ["--target=i686-none-linux-android24"],
}
MIX = """struct Early { void *p; int a; };
int early(struct Early *e) { return e->a; }
void mix(int guest) { void *p; p = guest; (void)p; }
struct Late { char c; double d; void *q; };
int late(struct Late *l) { return l->c; }
"""
BROKEN = """struct Early { void *p; };
int early(struct Early *e) { return !e->p; }
int broken(void) { return not_declared; }
struct Late { void *q; };
int late(struct Late *l) { return !l->q; }
"""


TYPEDEF = """typedef unsigned int u32;
typedef struct { char c; void *p; } Anon;
struct Tagged { void *q; int n; };
typedef struct { struct { void *r; } inner; char *s; } Outer;
int f(Anon *a, struct Tagged *t, Outer *o) { return a->c + t->n + (int)sizeof *o; }
"""


def checks_of_a_typedef(d, clang, target, flags):
    """The rewritten unit's layout checks, and whether the 64-bit compiler takes them."""
    unit = os.path.join(d, "typedef.c")
    Path(unit).write_text(TYPEDEF, encoding="utf-8", newline="\n")
    _rw, _i, text = gr.process(unit, TARGET64[target], os.path.join(d, "work-" + target), d, oracle_unit=unit, oracle_flags=flags, clang=clang)
    out = os.path.join(d, target + ".i")
    Path(out).write_bytes(text.encode("latin-1"))
    p = subprocess.run([clang] + TARGET64[target] + ["-w", "-x", "cpp-output", "-c", out, "-o", os.devnull], capture_output=True, text=True)
    return text, p.stderr if p.returncode else ""


def dump(headline="*** Dumping AST Record Layout", field="|", size="[sizeof=20, align=4]"):
    """A dump compile that prints the probe record and nothing else, in the given form."""
    lines = [headline, "         0 | struct p4_layout_probe"]
    lines += ["%10d %s   %s" % (off, field, decl) for off, decl in ((0, "char c"), (4, "void * p"), (8, "int[2] a"), (16, "void (*)(void) f"))]
    return "\n".join(lines + ["           | " + size]) + "\n"


class Dumped:
    returncode, stderr = 0, ""

    def __init__(self, stdout):
        self.stdout = stdout


def build_clang(cache):
    text = Path(cache).read_text(encoding="utf-8", errors="replace")
    for key in ("P4_CLANG", "CMAKE_C_COMPILER"):
        m = re.search(r"^%s:[A-Z]+=(.+)$" % key, text, re.M)
        if m:
            return m.group(1).strip()
    sys.exit("layout_oracle_test: no P4_CLANG in " + str(cache))


def stops(call):
    try:
        call()
    except SystemExit as e:
        return str(e.code)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clang", default="clang")
    ap.add_argument("--cache")
    a = ap.parse_args()
    clang = build_clang(a.cache) if a.cache else a.clang
    os.environ.pop("P4PC_BUILD_CACHE", None)        # the dump itself is under test, never a stored one
    failures = []
    with tempfile.TemporaryDirectory(prefix="p4-layout-test-") as d:
        units = {}
        for name, text in (("mix", MIX), ("broken", BROKEN)):
            units[name] = os.path.join(d, name + ".c")
            Path(units[name]).write_text(text, encoding="utf-8", newline="\n")
        for target, flags in TARGETS.items():
            try:
                recs = gr.oracle_layouts(units["mix"], flags, clang)
                got = {n: [f for _o, f in v[0]["fields"]] for n, v in recs.items()}
                want = {"struct Early": ["p", "a"], "struct Late": ["c", "d", "q"]}
                if got != want:
                    failures.append("%s: an int/pointer mix lost records: %s" % (target, got))
            except SystemExit as e:
                failures.append("%s: an int/pointer mix stopped the dump: %s" % (target, e.code))
            said = stops(lambda: gr.oracle_layouts(units["broken"], flags, clang))
            if said is None:
                failures.append("%s: a failed dump was accepted" % target)
            elif "not_declared" not in said:
                failures.append("%s: the stop does not name the compiler's error: %s" % (target, said))

        for target, flags in TARGETS.items():
            text, errors = checks_of_a_typedef(d, clang, target, flags)
            for want in ("sizeof(Anon) == 8", "__builtin_offsetof(Anon, p) == 4", "sizeof(struct Tagged) == 8", "sizeof(Outer) == 8"):
                if "_Static_assert(" + want not in text:
                    failures.append("%s: no layout check %s" % (target, want))
            if errors:
                failures.append("%s: the checked unit does not compile: %s" % (target, errors.strip().splitlines()[0]))
    check = getattr(gr, "checked_layouts", None)
    if not check or stops(lambda: check("unit.c", Dumped(dump() + dump(size="[size: 4]").replace("p4_layout_probe", "A")))) is None:
        failures.append("a dump that cannot be read was accepted")
    if check and check("unit.c", Dumped(dump())) != {}:
        failures.append("a unit without a record of its own: the probe is left in the records, or the dump is refused")
    for what, text in (("no record at all", ""), ("field lines in another form", dump(field=":"))):
        if not check or stops(lambda: check("unit.c", Dumped(text))) is None:
            failures.append("a dump with %s was accepted" % what)
    for f in failures:
        print("FAIL", f)
    if failures:
        sys.exit(1)
    print("layout oracle: %d targets, a mix keeps every record, a failed, empty or unreadable dump stops, a typedef's struct is checked"
          % len(TARGETS))


if __name__ == "__main__":
    main()
