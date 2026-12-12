#!/usr/bin/env python3
"""Write the x64 guards' baselines from a built x64 tree (docs/p3/WINDOWS.md "x64 guards"; tools/p3/x64_guards.py reads them).

    python tools/p3/gen_x64_config.py --build <x64 build dir> [--llvm <llvm-mingw dir>] [--only census|uninit|fall-off]

  config/port64w_census.txt   tools/port64/unit64.py report --census-refresh: the rewriter's rule counts per unit (the layout oracle is the compiler's record dump: one section
                              per clang major; review the diff before committing)
  config/uninit_expected.txt  tools/uninit_guard.py --list: every warning of the first kind found; a row that is already there keeps its reason, a new one gets `TODO: reason (...)`,
                              a row that no longer warns is dropped
  config/fall_off_allow.txt   tools/fall_off_guard.py: the functions that run into the next one; the reason of an existing row is kept, a new row gets the default reason, a stale row is dropped

The census and the allowlists are the baselines of the build the tree was made with (P3_RW_CLEAN default, the clang of the llvm-mingw pin): write them from a build of the default
configuration only.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CFG = ROOT / "config"
FALL_OFF_REASON = ("a Persona 3 decomp stub of an SCE kernel call (the `#pragma alias` bodies of src/rw/rwcore.c): a trap behind the prologue by design, nothing runs it: the tables "
                   "step binds the retail address to the port's own native. Found at the first x64 run; allowlisted, not reviewed one by one")


def run(cmd, check=True):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace")
    if check and p.returncode not in (0, 1):
        sys.exit(f"gen_x64_config: {' '.join(str(c) for c in cmd[:3])}: rc={p.returncode}\n{p.stdout}{p.stderr}")
    return p


def write(path, lines):
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def census(build, llvm, android_clang=None, linux_clang=None):
    """android_clang: the NDK's clang of an Android build tree (gen/obj64a): the census baseline of that target, config/port64android_census.txt;
    linux_clang: the clang of a Linux x86-64 build tree (-DP3_LINUX64=ON, gen/obj64l): config/port64l_census.txt"""
    gen = build / "gen"
    sub, name = ("obj64a", "port64android_census.txt") if android_clang else ("obj64l", "port64l_census.txt") if linux_clang else ("obj64w", "port64w_census.txt")
    cmd = [sys.executable, "-W", "ignore", ROOT / "tools/port64/unit64.py", "report", "--dir", gen / sub / "units",
           "--census-refresh", CFG / name, "--clang", android_clang or linux_clang or llvm / "bin/clang.exe"]
    if (gen / "rw_clean_units.txt").is_file():
        cmd += ["--rw-clean-units", gen / "rw_clean_units.txt"]
    p = run(cmd)
    print((p.stdout + p.stderr).strip().splitlines()[-1])


def merge(path, new, key, row):
    """the file's comment lines, then `new` rows (key -> row text) with the reasons of rows already in the file kept"""
    old, header = {}, []
    if Path(path).is_file():
        for l in Path(path).read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            if l.startswith("#"):
                header.append(l)
            else:
                old[key(l)] = l
    out = header[:]
    kept = added = 0
    for k, text in sorted(new.items()):
        if k in old:
            out.append(old[k])
            kept += 1
        else:
            out.append(text)
            added += 1
    dropped = len(set(old) - set(new))
    write(path, out)
    print(f"{Path(path).name}: {kept} kept, {added} new, {dropped} dropped")


def uninit(build, llvm):
    gen = build / "gen"
    p = run([sys.executable, ROOT / "tools/uninit_guard.py", "--units-dir", gen / "obj64w/units", "--gen", gen, "--expected", CFG / "uninit_expected.txt", "--list"])
    rows = {}
    for l in p.stdout.splitlines():
        f = l.split("\t")
        if len(f) >= 5:
            rows[tuple(f[:3])] = l
    merge(CFG / "uninit_expected.txt", rows, lambda l: tuple(l.split("\t")[:3]), None)


def fall_off(build, llvm):
    """every function the guard finds with its allowlist emptied (the module's own reader replaced for this run), merged into config/fall_off_allow.txt"""
    import contextlib
    import io
    gen = build / "gen"
    objs = sorted((gen / "obj64w/units").rglob("*.64.o"))
    lst = gen / "fall-off-objects.txt"
    write(lst, [o.as_posix() for o in objs])
    sys.path.insert(0, str(ROOT / "tools"))
    import fall_off_guard
    fall_off_guard.load_allowed = lambda path=None: {}
    out, err = io.StringIO(), io.StringIO()
    argv, sys.argv = sys.argv, ["fall_off_guard.py", "--objdump", str(llvm / "bin/llvm-objdump.exe"), "--objects-file", str(lst), "--warn-only"]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            fall_off_guard.main()
    except SystemExit:
        pass
    finally:
        sys.argv = argv
    found = {}
    for l in (out.getvalue() + err.getvalue()).splitlines():
        m = re.match(r"fall_off_guard: (\S+) \((\S+)\) ends in", l)
        if m:
            found[m[1]] = f"{m[1]}	{FALL_OFF_REASON}"
    merge(CFG / "fall_off_allow.txt", found, lambda l: l.split("	")[0], None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True, type=Path)
    ap.add_argument("--llvm", type=Path, default=Path(os.environ.get("P4PC_LLVM_MINGW", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "toolchains", "llvm-mingw-20261006-ucrt-x86_64"))))
    ap.add_argument("--only", choices=("census", "uninit", "fall-off"))
    ap.add_argument("--android-clang", type=Path, help="the NDK's clang: the build dir is an Android build (rbuild.sh --android): only the census is written, to config/port64android_census.txt")
    ap.add_argument("--linux-clang", type=Path, help="the clang of a Linux x86-64 build (-DP3_LINUX64=ON; the image's /usr/bin/clang): only the census is written, to config/port64l_census.txt")
    a = ap.parse_args()
    if a.android_clang:
        census(a.build, a.llvm, a.android_clang)
        return
    if a.linux_clang:
        census(a.build, a.llvm, None, a.linux_clang)
        return
    for name, fn in (("census", census), ("uninit", uninit), ("fall-off", fall_off)):
        if a.only in (None, name):
            fn(a.build, a.llvm)


if __name__ == "__main__":
    main()
