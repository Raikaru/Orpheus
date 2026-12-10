#!/usr/bin/env python3
"""The x64 build's guards over the rewritten mirror and the port's objects (docs/p3/WINDOWS.md "x64 guards"): the rewriter's census, no fused multiply-add, undefined behaviour
the matching C leaves in the mirror, and the CRT boundary. Izanagi's tools, with Persona 3's baselines in config/:

  census    tools/port64/unit64.py report --census-baseline config/port64w_census.txt --baseline config/port64_unsupported.txt
            (the rewriter's rule counts per unit are a contract: a change in the mirror, the ABI table or the rewriter that moves one is reviewed, and
            `python tools/p3/gen_x64_config.py --build DIR` rewrites the baseline)
  no-fma    tools/check_no_fma.py, config/no_fma.json: no vfmadd*/vfmsub*/vfnmadd*/vfnmsub* in the port's own machine code
  ub        tools/uninit_guard.py (config/uninit_expected.txt: the reads of never-assigned locals and the missing returns the first run found, allowlisted) and
            tools/fall_off_guard.py (config/fall_off_allow.txt, config/fall_off_noreturn.txt): a function whose body clang deleted and that runs into the next one
  crt       tools/crt_guard.py, config/crt_host_adapters.json (no reviewed adapter yet): every external of the mirror is a retail function, a port name or a reviewed
            host name; a retail CRT name bound to a trap (a libc function the port has no body for) is named

Modes (--census/--crt: off|report|fail; --ub/--nofma: fail|warn): report and warn print the findings and go on, fail fails the p3pc link. The defaults of
cmake/p3/910-x64-guards.cmake: census report (the counts move with every mirror change; a reviewer refreshes them), no-fma fail (zero findings), ub fail
(allowlisted), crt report (one finding: asinf has no native body).

    x64_guards.py --gen GEN --units-dir GEN/obj64w/units --decomp decomp --clang CLANG --nm NM --objdump OBJDUMP
                  --mirror-objects LIST --native-objects LIST --definitions LIST [--host-lib F]... [--host-name N]... [--census M] [--ub M] [--nofma M] [--crt M] --stamp FILE

The run is skipped when nothing it reads changed since the stamp was written (object files, baselines, tools, modes); the output of the last run is GEN/x64-guards.log.
"""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS = ROOT / "tools"
CFG = ROOT / "config"
INPUTS = [CFG / n for n in ("port64w_census.txt", "port64_unsupported.txt", "no_fma.json", "uninit_expected.txt", "fall_off_allow.txt", "fall_off_noreturn.txt",
                            "crt_host_adapters.json", "host_symbols_allow.txt", "call_traps.txt")] + \
         [TOOLS / n for n in ("check_no_fma.py", "uninit_guard.py", "fall_off_guard.py", "crt_guard.py", "crt_flow.py", "gen_port.py", "port64/unit64.py")] + [Path(__file__)]


def lines(path):
    return [l.strip() for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def digest(args, object_lists):
    h = hashlib.sha256()
    h.update(repr((args.census, args.ub, args.nofma, args.crt, args.clang, args.census_baseline)).encode())
    for f in INPUTS + [Path(p) for lst in object_lists for p in lst]:
        try:
            st = f.stat()
            h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
        except OSError:
            h.update(f"{f}:missing".encode())
    return h.hexdigest()


def run(label, cmd, log):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace")
    text = (p.stdout + p.stderr).strip()
    log.append(f"== {label}: rc={p.returncode}\n{text}\n")
    return p.returncode, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gen", required=True)
    ap.add_argument("--units-dir", required=True)
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--clang", required=True)
    ap.add_argument("--nm", required=True)
    ap.add_argument("--objdump", required=True)
    ap.add_argument("--mirror-objects", required=True, help="file: the rewritten mirror units, one per line")
    ap.add_argument("--native-objects", required=True, help="file: the port's and the library's objects (no-fma scope)")
    ap.add_argument("--definitions", required=True, help="file: every object that defines names the mirror calls (port, library, tables)")
    ap.add_argument("--host-lib", action="append", default=[])
    ap.add_argument("--host-name", action="append", default=[])
    ap.add_argument("--census", default="report", choices=("off", "report", "fail"))
    ap.add_argument("--census-baseline", default=str(CFG / "port64w_census.txt"), help="the reviewed rule counts of this target (win64: config/port64w_census.txt, Android: config/port64android_census.txt)")
    ap.add_argument("--ub", default="fail", choices=("fail", "warn"))
    ap.add_argument("--nofma", default="fail", choices=("fail", "warn"))
    ap.add_argument("--crt", default="report", choices=("off", "report", "fail"))
    ap.add_argument("--stamp", required=True)
    a = ap.parse_args()
    gen = Path(a.gen)
    mirror, native, defs = lines(a.mirror_objects), lines(a.native_objects), lines(a.definitions)
    dig = digest(a, [mirror, native, defs])
    stamp = Path(a.stamp)
    if stamp.is_file() and stamp.read_text().strip() == dig:
        print("x64 guards: nothing changed since the last run (%s)" % (gen / "x64-guards.log"))
        return 0
    py = sys.executable
    log, failed, summary = [], [], []

    def judge(name, mode, rc, text, fail_mode="fail"):
        last = text.splitlines()[-1] if text else ""
        if rc == 0:
            summary.append(f"{name}: ok ({last})")
        elif mode == fail_mode:
            failed.append(name)
            summary.append(f"{name}: FAILED")
            print(text, file=sys.stderr)
        else:
            summary.append(f"{name}: {mode}: findings (see {gen / 'x64-guards.log'})")
            print(f"x64 guards: {name} ({mode} mode):\n" + "\n".join(("  " + l) for l in text.splitlines()[:40]), file=sys.stderr)

    if a.census != "off":
        cmd = [py, "-W", "ignore", TOOLS / "port64/unit64.py", "report", "--dir", a.units_dir, "--census-baseline", a.census_baseline,
               "--baseline", CFG / "port64_unsupported.txt", "--clang", a.clang]
        rwc = gen / "rw_clean_units.txt"
        if rwc.is_file():
            cmd += ["--rw-clean-units", rwc]
        rc, text = run("census", cmd, log)
        judge("census", a.census, rc, text)
    objdump = ["--objdump", a.objdump]
    # no-fma looks at the rewritten mirror and at the port's own objects: one list of both
    both = gen / "no-fma-x64-objects.txt"
    both.write_text(chr(10).join(mirror + native) + chr(10), encoding="utf-8")
    rc, text = run("no-fma", [py, TOOLS / "check_no_fma.py", "--objects-file", both, *objdump, "--policy", CFG / "no_fma.json", "--summary", gen / "no-fma-x64.json"], log)
    judge("no-fma", a.nofma, rc, text, fail_mode="fail")
    warn = ["--warn-only"] if a.ub == "warn" else []
    rc1, t1 = run("uninit", [py, TOOLS / "uninit_guard.py", "--units-dir", a.units_dir, "--gen", gen, "--expected", CFG / "uninit_expected.txt", *warn], log)
    rc2, t2 = run("fall-off", [py, TOOLS / "fall_off_guard.py", *objdump, "--objects-file", a.mirror_objects, *warn], log)
    judge("ub", a.ub, rc1 or rc2, (t1 + "\n" + t2).strip(), fail_mode="fail")
    if a.crt != "off":
        cmd = [py, TOOLS / "crt_guard.py", "--objects-file", a.mirror_objects, "--definitions-file", a.definitions, "--decomp", a.decomp, "--build", gen,
               "--nm", a.nm, "--objdump", a.objdump, "--report", gen / "crt-x64.json", "--adapter-policy", CFG / "crt_host_adapters.json", "--skip-flow"]
        for h in a.host_lib:
            cmd += ["--host-lib", h]
        for h in a.host_name:
            cmd += ["--host-name", h]
        rc, text = run("crt", cmd, log)
        judge("crt", a.crt, rc, text)
    (gen / "x64-guards.log").write_text("\n".join(log), encoding="utf-8")
    print("x64 guards: " + "; ".join(summary))
    if failed:
        print("x64 guards: failed: " + ", ".join(failed) + f" (the allowlists and baselines are in config/; `python tools/p3/gen_x64_config.py --build <build dir>` writes them from a build)", file=sys.stderr)
        return 1
    stamp.write_text(dig + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
