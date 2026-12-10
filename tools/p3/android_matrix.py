#!/usr/bin/env python3
"""android_matrix.py: the routes of tools/p3/matrix-routes.tsv on the phone, compared with a desktop proof matrix run.

    python tools/p3/android_matrix.py --set smoke|story --desktop DIR --out DIR [--routes a,b] [--desktop-target lx|w64] [--timeout-factor F]

`DIR` of --desktop is the evidence directory of a `tools/p3/matrix.py` run of the same commit (runs/new/<route>-<target>.out.gz and .audio.sha256). For every route of the set
tools/p3/android_run.py runs it in the debug APK (one phone session per route, so the lab phone is free between them for Izanagi's land checks), and tools/p3/android_compare.py
compares the run with the desktop one: the steps in order, the flip of every step, the `[state flip=...]` lines, the end, the TRAP lines, the PCM hash of the audio. The table is
written to OUT/android-matrix.md and .json. Exit 0 when every route ended as the matrix says it must and is identical to the desktop run.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import matrix  # noqa: E402

SAVES = Path(os.environ.get("ORPHEUS_SAVES", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-saves")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="smoke")
    ap.add_argument("--routes")
    ap.add_argument("--desktop", required=True)
    ap.add_argument("--desktop-target", default="lx")
    ap.add_argument("--out", required=True)
    ap.add_argument("--serial", default="R5CN205LHRV")
    ap.add_argument("--timeout-factor", type=float, default=1.0, help="the phone's limit per route is the Linux limit of the manifest times this")
    ap.add_argument("--env", action="append", default=[], help="NAME=VALUE for every run (P4PC_RENDER_THREAD=1: the player's render thread, which the scripted routes leave off)")
    ap.add_argument("--retry-busy", type=int, default=60, help="how many times a route waits (30 s each) for the phone before it is reported as not run")
    a = ap.parse_args()
    routes = matrix.select_routes(matrix.read_manifest(), a.set, a.routes)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    desk = Path(a.desktop) / "runs" / "new"
    rows = []
    for r in routes:
        tag = "%s-a" % r.name
        cmd = [sys.executable, str(HERE / "android_run.py"), "--serial", a.serial, "run", "--route", r.route, "--tag", tag, "--out", str(out), "--timeout", str(int(r.secs * a.timeout_factor)),
               "--expect", str(int(r.end.split()[1]) if r.end.startswith("exit ") else 0)]
        if r.fixture:
            cmd += ["--save-in", str(SAVES / ("%s.save.tar" % r.fixture))]
        if r.params:
            cmd += ["--params", r.params]
        if r.wrap:
            cmd += ["--wrap-exit"]
        for kv in a.env:
            cmd += ["--env", kv]
        t0 = time.time()
        rc = 3
        for attempt in range(a.retry_busy):
            rc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).returncode
            if rc != 3:
                break
            time.sleep(30)
        row = dict(route=r.name, fixture=r.fixture or "-", rc=rc, wall=round(time.time() - t0))
        dout = desk / ("%s-%s.out.gz" % (r.name, a.desktop_target))
        dsha = desk / ("%s-%s.audio.sha256" % (r.name, a.desktop_target))
        aout, ahash = out / (tag + ".out"), out / (tag + ".audio.hash")
        if rc == 3:
            row.update(verdict="NOT RUN (phone busy)")
        elif not aout.exists():
            row.update(verdict="NO OUTPUT (rc=%d)" % rc)
        elif not dout.exists():
            row.update(verdict="NO DESKTOP RUN")
        else:
            c = subprocess.run([sys.executable, str(HERE / "android_compare.py"), str(aout), str(dout), "--android-audio", str(ahash), "--desktop-audio", str(dsha),
                                "--json", str(out / (tag + ".compare.json"))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            (out / (tag + ".compare.txt")).write_text(c.stdout, encoding="utf-8")
            j = json.loads((out / (tag + ".compare.json")).read_text()) if (out / (tag + ".compare.json")).exists() else {}
            row.update(verdict="IDENTICAL" if c.returncode == 0 else "DIFFERENT", android=j.get("android"), desktop=j.get("desktop"), text=(j.get("result") or {}).get("text", c.stdout[-200:]))
        rows.append(row)
        print("%-9s %-4s rc=%s %4ds %s %s" % (r.name, a.desktop_target, rc, row["wall"], row["verdict"], row.get("text", "")), flush=True)
    md = ["| route | fixture | phone rc | wall s | steps | final flip | TRAP | audio | vs %s |" % a.desktop_target, "|---|---|---|---|---|---|---|---|---|"]
    for w in rows:
        an = w.get("android") or {}
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (w["route"], w["fixture"], w["rc"], w["wall"], an.get("steps", "-"), an.get("flip", "-"), an.get("traps", "-"),
                                                                    (an.get("audio") or "-")[:12], w["verdict"] + ("" if w["verdict"] == "IDENTICAL" else ": " + str(w.get("text", ""))[:120])))
    (out / "android-matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out / "android-matrix.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    bad = [w for w in rows if w["verdict"] != "IDENTICAL"]
    print("%d of %d routes identical to the desktop run" % (len(rows) - len(bad), len(rows)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
