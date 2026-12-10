#!/usr/bin/env python3
"""ws_pnach.py OUTDIR [PNACH|URL]: the folder `runhook.py --patches` takes, holding the [Widescreen 16:9] rows of the community PCSX2 patch for SLUS-21621 (docs/p3/WIDESCREEN.md).

The patch (pcsx2_patches, patches/SLUS-21621_94A82AAA.pnach; authors nemesis2000, devina, CeruleansBlue, Arapapa, The Calculator, Alexankitty) has no licence file: it is fetched
here at run time, never stored in this repository. The rows go into OUTDIR/SLUS-21621_94A82AAA.pnach WITHOUT their group header, so that PCSX2 applies them unconditionally
(a headed group needs the EnableWideScreenPatches setting, which the hook's settings do not offer). OUTDIR must not exist (nothing is ever deleted or overwritten).
"""
import os
import sys
import urllib.request

URL = "https://raw.githubusercontent.com/PCSX2/pcsx2_patches/main/patches/SLUS-21621_94A82AAA.pnach"
SECTION = "[Widescreen 16:9]"


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    out = a[0]
    src = a[1] if len(a) > 1 else URL
    if os.path.exists(out):
        print("exists:", out)
        return 2
    text = urllib.request.urlopen(src).read().decode("utf-8", "replace") if src.startswith("http") else open(src, encoding="utf-8", errors="replace").read()
    rows, sect = [], None
    for line in text.splitlines():
        if line.startswith("["):
            sect = line.strip()
        elif sect == SECTION and line.startswith("patch="):
            rows.append(line.strip())
    if not rows:
        print("no rows in", SECTION)
        return 1
    os.makedirs(out)
    with open(os.path.join(out, "SLUS-21621_94A82AAA.pnach"), "w", newline="\n") as f:
        f.write("// the %s rows of PCSX2 pcsx2_patches SLUS-21621_94A82AAA.pnach, without the group header (always on)\n" % SECTION + "\n".join(rows) + "\n")
    print(len(rows), "rows ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
