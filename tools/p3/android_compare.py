#!/usr/bin/env python3
"""android_compare.py: is an Android run of a route the same run as a desktop one? The proof matrix's comparison (tools/p3/matrix.py `Matrix.compare`: the steps in order, the flips
of every step, the `[state flip=...]` lines, the end, the TRAP count, the final flip, the audio hash) between the output of `tools/p3/android_run.py run` and the `.out` of a
desktop run of the same route and commit, plus tools/p3/routes/compare.py's report.

    python tools/p3/android_compare.py ANDROID.out DESKTOP.out[.gz] [--android-audio audio.hash] [--desktop-audio FILE.audio.sha256 | SHA256] [--json OUT.json]

The Android audio hash is the `sha256=` of the game's `audio.hash` (P4PC_AUDIO_HASH), the desktop one the first word of rrun.sh's `.audio.sha256` line (or the hash itself).
Exit code 0 when the runs are identical, 1 when they differ, 2 when an input is missing.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import matrix  # noqa: E402


def android_hash(path):
    if not path or not Path(path).exists():
        return None
    m = re.search(r"sha256=([0-9a-f]{64})", Path(path).read_text(errors="replace"))
    return m.group(1) if m else None


def desktop_hash(arg):
    if not arg:
        return None
    if re.fullmatch(r"[0-9a-f]{64}", arg):
        return arg
    p = Path(arg)
    if not p.exists() or not p.read_text(errors="replace").strip():
        return None
    return p.read_text().split()[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("android_out")
    ap.add_argument("desktop_out")
    ap.add_argument("--android-audio")
    ap.add_argument("--desktop-audio")
    ap.add_argument("--json")
    a = ap.parse_args()
    for f in (a.android_out, a.desktop_out):
        if not Path(f).exists():
            print("android_compare: %s is missing" % f)
            return 2
    ra = dict(info=matrix.read_out(a.android_out), audio=android_hash(a.android_audio))
    rb = dict(info=matrix.read_out(a.desktop_out), audio=desktop_hash(a.desktop_audio))
    for r in (ra, rb):
        r["flip"] = r["info"]["flip"]
    res = matrix.Matrix.compare(None, ra, rb)
    print("android : %d steps, end %s, final flip %d, %d TRAP, %d state lines, audio %s" % (len(ra["info"]["steps"]), ra["info"]["end"], ra["flip"], ra["info"]["traps"], len(ra["info"]["states"]), (ra["audio"] or "-")[:16]))
    print("desktop : %d steps, end %s, final flip %d, %d TRAP, %d state lines, audio %s" % (len(rb["info"]["steps"]), rb["info"]["end"], rb["flip"], rb["info"]["traps"], len(rb["info"]["states"]), (rb["audio"] or "-")[:16]))
    print("compare : %s" % res["text"])
    desktop_plain = a.desktop_out
    if a.desktop_out.endswith(".gz"):   # routes/compare.py reads plain text
        import gzip
        import shutil
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix="android_compare-")) / "desktop.out"
        with gzip.open(a.desktop_out, "rb") as fi, open(tmp, "wb") as fo:
            shutil.copyfileobj(fi, fo)
        desktop_plain = str(tmp)
    rc = subprocess.run([sys.executable, str(HERE / "routes" / "compare.py"), a.android_out, desktop_plain], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print("routes/compare.py rc=%d: %s" % (rc.returncode, rc.stdout.strip().replace("\n", " | ")))
    if a.json:
        Path(a.json).write_text(json.dumps(dict(result=res, android=dict(steps=len(ra["info"]["steps"]), end=ra["info"]["end"], flip=ra["flip"], traps=ra["info"]["traps"], audio=ra["audio"]),
                                                 desktop=dict(steps=len(rb["info"]["steps"]), end=rb["info"]["end"], flip=rb["flip"], traps=rb["info"]["traps"], audio=rb["audio"])), indent=1))
    print("IDENTICAL" if res["identical"] else "DIFFERENT")
    return 0 if res["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
