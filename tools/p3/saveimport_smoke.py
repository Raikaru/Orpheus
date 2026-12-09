#!/usr/bin/env python3
"""saveimport_smoke.py: smoke-test community-save fixtures in Orpheus (docs/p3/SAVE-IMPORT.md).

  saveimport_smoke.py [--route R] [--bin FILE | --win64] [--tag-prefix P] [--tsv OUT] [-t SECS] [-e VAR=VAL]... FIXTURE.save.tar...

For each fixture: rrun.sh runs tools/p3/routes/smoke-community.route (LOAD GAME slot 1, the shot, the COMMAND menu's Status page, a walk) with the fixture as
the memory card (`--save-in`), The Answer's SaveG fixtures through lib/load_slot1_answer.route. One TSV row per fixture: what the route reached
(SMOKE loaded / control / menu / walk, or with --route smoke-fight.route: entrance / floor / battle / fight-over), how it ended (exit code, FAIL line), the flips, the calendar and the party of the last state line, the TRAP count.
Serial (one run at a time, the host's slots are shared). rrun.sh's own variables apply (ORPHEUS_RUN_HOST, ...). Exit code: 0 when every fixture ran to the
end of the route with no TRAP, 1 otherwise.
"""
import argparse
import os
import re
import subprocess
import sys
import shutil
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.environ.get("ORPHEUS_SHOTS", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-shots"))


def bash():
    """Git Bash: on Windows `bash` on the PATH can be WSL's, which does not see C:/ paths (the rrun.sh scripts want MSYS)."""
    for c in (os.environ.get("BASH") if os.environ.get("BASH", "").endswith(".exe") else None, "C:/Program Files/Git/usr/bin/bash.exe", "C:/Program Files/Git/bin/bash.exe"):
        if c and os.path.exists(c):
            return c
    return shutil.which("bash") or "bash"


def scenario(tar):
    with tarfile.open(tar) as t:
        return "answer" if any("SaveG" in m.name for m in t.getmembers()) else "any"


def parse(out):
    r = {"reached": [], "fail": "", "flips": "", "state": "", "traps": 0, "exit": ""}
    if not os.path.exists(out):
        r["fail"] = "no output file"
        return r
    last = ""
    with open(out, errors="replace") as f:
        for ln in f:
            m = re.search(r"\[input_script\] log: flip=(\d+) SMOKE ([\w-]+)", ln)
            if m:
                r["reached"].append(m.group(2))
            if "INPUT_SCRIPT FAIL" in ln and not r["fail"]:
                r["fail"] = ln.strip().split("INPUT_SCRIPT FAIL", 1)[1].strip()[:140]
            m = re.search(r"\[input_script\] exit (\d+) at flip=(\d+)", ln)
            if m:
                r["exit"], r["flips"] = m.group(1), m.group(2)
            if ln.startswith("[state flip="):
                last = ln
            if ln.startswith("p4pc: TRAP "):
                r["traps"] += 1
    if last:
        d = re.search(r"date=(\S+\(day \d+\) time=\d+)", last)
        fld = re.search(r"field=(\S+)", last)
        pty = re.search(r"fparty (.*?) equipped", last)
        r["state"] = "%s %s | %s" % (fld.group(1) if fld else "?", d.group(1) if d else "?", pty.group(1) if pty else "")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fixtures", nargs="+")
    ap.add_argument("--route", default=os.path.join(HERE, "routes", "smoke-community.route"))
    ap.add_argument("--bin")
    ap.add_argument("--win64", action="store_true")
    ap.add_argument("--tag-prefix", default="si-")
    ap.add_argument("--tsv", default="")
    ap.add_argument("-t", type=int, default=600)
    ap.add_argument("-e", action="append", default=[])
    ap.add_argument("--pictures", action="store_true")
    a = ap.parse_args()
    rows = []
    bad = 0
    for fx in a.fixtures:
        base = re.sub(r"\.save\.tar$", "", os.path.basename(fx))
        tag = a.tag_prefix + re.sub(r"[^A-Za-z0-9]+", "", base.replace("gf-", ""))[:40]
        env = dict(os.environ, P4PC_INPUT_SCRIPT=a.route, ROUTE_PARAMS="LOAD=" + scenario(fx), P4PC_INPUT_STATE_LOG="1")
        cmd = [bash(), os.path.join(HERE, "remote", "rrun.sh"), "-t", str(a.t), "-n", tag, "--save-in", fx]
        cmd += ["--pictures"] if a.pictures else ["--no-pictures"]
        if a.bin:
            cmd += ["--bin", a.bin]
        if a.win64:
            cmd += ["--win64"]
        if not a.pictures:
            cmd += ["-e", "P4PC_TURBO=2"]
        for e in a.e:
            cmd += ["-e", e]
        t0 = time.time()
        p = subprocess.run(cmd, env=env, capture_output=True, text=True)
        r = parse(os.path.join(SHOTS, "remote-%s.out" % tag))
        host = re.search(r"run host (\S+)", p.stdout + p.stderr)
        ok = r["exit"] == "0" and not r["traps"] and p.returncode == 0
        bad += not ok
        row = [base, "answer" if scenario(fx) == "answer" else "journey", "OK" if ok else "FAIL", ">".join(r["reached"]) or "-", r["flips"] or "-",
               "TRAP=%d" % r["traps"], r["fail"] or "-", r["state"] or "-", host.group(1) if host else "?", "%ds" % (time.time() - t0), tag]
        rows.append(row)
        print("\t".join(row), flush=True)
    if a.tsv:
        with open(a.tsv, "w") as f:
            f.write("fixture\tscenario\tresult\treached\tflips\ttraps\tfail\tstate\thost\twall\ttag\n")
            for row in rows:
                f.write("\t".join(row) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
