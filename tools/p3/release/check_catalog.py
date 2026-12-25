#!/usr/bin/env python3
"""The release check for RecompLauncher's store listing: does it hand each system the right file of a release?

    python3 tools/p3/release/check_catalog.py --tag vX.Y.Z --sums SHA256SUMS.txt [--catalog URL-or-FILE]

The launcher takes the file its catalog's pattern names (https://recomplauncher.com/pc-catalog.json, field "assets" of our entry; the
pattern beats the launcher's own scoring of the file names). The pattern is kept in the store's developer pages, not in this repository:
with the wrong one every player of that system gets the wrong file, whatever the release holds (v0.3.9: "linux-i386" for Linux, issue
#11). Run this after publishing a release, and again when the store has read it (a few hours).

Exit 0: every pattern names our file, and where the store already has this release, its file and SHA-256 are ours.
Exit 1: the listing hands out a wrong file (fix it at https://recomplauncher.com/dev).
Exit 3: the patterns are right, but the store has not read this release yet: run it again later."""
import argparse
import fnmatch
import json
import sys
import urllib.request

CATALOG = "https://recomplauncher.com/pc-catalog.json"
REPO = "Raikaru/Orpheus"
# what each system of the listing has to get (the launcher runs x86-64 and arm64 PCs only: the 32-bit zips are for players who ask)
WANT = {"windows": "Orpheus-%s-windows-x64.zip", "linux": "Orpheus-%s-linux-x64.zip", "android": "Orpheus-%s-android-arm64.apk"}


def load(where):
    if where.startswith("http"):
        req = urllib.request.Request(where, headers={"User-Agent": "Orpheus-release-check"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    with open(where, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", required=True, help="the release, vX.Y.Z")
    ap.add_argument("--sums", required=True, help="the release's SHA256SUMS.txt (its names are the release's files)")
    ap.add_argument("--catalog", default=CATALOG, help="the catalog's address, or a saved copy")
    a = ap.parse_args(argv)
    sums = {}
    with open(a.sums, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2:
                sums[parts[1].lstrip("*")] = parts[0].lower()
    entry = next((x for x in load(a.catalog).get("apps", []) if str(x.get("repo", "")).lower() == REPO.lower()), None)
    if entry is None:
        print("check_catalog: FAIL: the catalog has no entry for %s" % REPO)
        return 1
    bad, waiting = False, False
    read = str(entry.get("tag", "")) == a.tag
    for system, form in WANT.items():
        ours = form % a.tag
        if ours not in sums:
            print("%s: FAIL: the release has no %s (the names must stay as they are: the listing's pattern is matched against them)" % (system, ours))
            bad = True
            continue
        pattern = (entry.get("assets") or {}).get(system)
        if not pattern:
            print("%s: note: the listing names no file; the launcher scores the names itself" % system)
        else:
            hits = [n for n in sums if fnmatch.fnmatchcase(n.lower(), pattern.lower())]
            if hits != [ours]:
                print("%s: FAIL: the listing's pattern %r takes %s, not %s" % (system, pattern, ", ".join(hits) or "nothing", ours))
                bad = True
                continue
        if not read:
            print("%s: pattern OK (%s)" % (system, pattern or "-"))
            waiting = True
            continue
        got = (entry.get("files") or {}).get(system) or {}
        if got.get("name") != ours or str(got.get("sha256", "")).lower() != sums[ours]:
            print("%s: FAIL: the store hands out %s (sha256 %s), the release is %s (%s)" % (system, got.get("name"), got.get("sha256"), ours, sums[ours]))
            bad = True
        else:
            print("%s: OK %s" % (system, ours))
    if bad:
        print("check_catalog: FAILED")
        return 1
    if waiting:
        print("check_catalog: the store still has %s, not %s: run again later" % (entry.get("tag"), a.tag))
        return 3
    print("check_catalog: all OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
