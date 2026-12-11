#!/usr/bin/env python3
"""slscan.py: the Social Link state of memory-card fixtures (docs/p3/SAVE-IMPORT.md "Social Links of the fixtures"): which link is at which rank, which rank-up is due,
which link is reversed, so a route can be keyed on a state the save already has (docs/p3/INPUT-SCRIPTS.md "Daily life").

    python tools/p3/slscan.py [FIXTURE.save.tar | GLOB ...]       (default: <saves>/*.save.tar, or $ORPHEUS_SAVES/*.save.tar)
    python tools/p3/slscan.py --summary                           one line per fixture: date, the links with a rank-up due, the reversed links, the ranks 0..9 / T = 10 of links 0-29

What it reads (decomp include/Main/datSocialLink.h `DatSocialLinkBlock`, which is the whole of save record 3, 0x508 bytes; the flags are record 0x11):
  socialLinkStat[30]     s8 at +2: the rank (0 = not open, 1..10)
  socialLinkExp[30]      u32 at +0x20: the experience towards the next rank (it stops at the limit of the rank, func_0016e2b0)
  points[30], lastMetDay[30]
  flag 0x400 + link * 0x20 + rank   "the event of this rank may play" (datSetSocialLinkRankReadyFlag): set when the experience reached the limit; DUE = the flag of rank + 1 for a link of rank 1..9
  flag 0x900 + link      the link is reversed (FUN_00171c40(link, 1): the script's flag 0xa14 asks for it; 0xa15 repairs); flag 0x940 + link: the link is cut (datSetSocialLinkBrokenFlag)
The link ids are the indices of gDatSocialLinkArcana (decomp g_data.c): 0 Fool (SEES), 1 Magician (Kenji), 2 Priestess and 3 Empress (the female protagonist's), 4 Emperor (Student Council),
5 Hierophant (Bunkichi and Mitsuko), 6 Lovers (Yukari), 7 Priestess (Fuuka), 8 Empress (Mitsuru), 9 Aeon (Aigis), 10 Strength, 11 Justice (Chihiro), 12-14 Chariot (the club: Kazushi),
15 Justice, 16 Hermit, 17-19 Fortune, 20 Strength, 21 Hanged Man, 22 Death, 23 Temperance, 24 Devil, 25 Tower, 26 Star (Mamoru), 27 Moon, 28 Sun, 29 Judgement.
No game data is stored by this tool; it only reads fixtures that are on the local machine.
"""
import glob
import os
import struct
import sys
import tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import saveimport as si  # noqa: E402

ARC = {1: "Fool", 2: "Magician", 3: "Priestess", 4: "Empress", 5: "Emperor", 6: "Hierophant", 7: "Lovers", 8: "Chariot", 9: "Justice", 10: "Hermit", 11: "Fortune",
       12: "Strength", 13: "Hanged", 14: "Death", 15: "Temperance", 16: "Devil", 17: "Tower", 18: "Star", 19: "Moon", 20: "Sun", 21: "Judgement", 22: "Aeon"}
LINK_ARC = [1, 2, 3, 4, 5, 6, 7, 3, 4, 22, 12, 9, 8, 8, 8, 9, 10, 11, 11, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]


def load(path):
    t = tarfile.open(path)
    for m in t.getmembers():
        n = m.name.split("/")[-1]
        if m.isfile() and n.startswith("BASLUS") and "Save" in n and not n.endswith((".sys", ".ico")):
            return si.P3Image(t.extractfile(m).read())
    return None


def flag(fl, bit):
    return (struct.unpack_from("<I", fl, 4 * (bit // 32))[0] >> (bit % 32)) & 1


def scan(path):
    """-> (image, [(link, rank, exp, due, reversed, cut, points, lastMetDay)]) or None"""
    img = load(path)
    if img is None or img.record(3) is None or img.record(0x11) is None:
        return None
    blk, fl = img.record(3), img.record(0x11)
    st = struct.unpack_from("<30b", blk, 0x002)
    exp = struct.unpack_from("<30I", blk, 0x020)
    last = struct.unpack_from("<30h", blk, 0x0b6)
    pts = struct.unpack_from("<30h", blk, 0x0f2)
    rows = []
    for k in range(30):
        due = flag(fl, 0x400 + k * 0x20 + st[k]) if 0 < st[k] < 10 else 0
        rows.append((k, st[k], exp[k], due, flag(fl, 0x900 + k), flag(fl, 0x940 + k), pts[k], last[k]))
    return img, rows


def main(argv):
    summary = "--summary" in argv
    pats = [a for a in argv if not a.startswith("--")]
    if not pats:
        pats = [os.path.join(os.environ.get("ORPHEUS_SAVES", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-saves")), "*.save.tar")]
    paths = sorted(p for pat in pats for p in glob.glob(pat))
    for p in paths:
        r = scan(p)
        if r is None:
            continue
        img, rows = r
        name = os.path.basename(p)[:-len(".save.tar")]
        if summary:
            due = ",".join("L%d r%d" % (k, lv) for k, lv, ex, d, rv, cu, pt, ld in rows if d)
            rev = ",".join("L%d" % k for k, lv, ex, d, rv, cu, pt, ld in rows if rv)
            lv = "".join("T" if l == 10 else ("%x" % l if 0 <= l < 10 else "?") for _k, l, *_ in rows)
            print("%-28s %-36s due:%s rev:%s lv:%s" % (name, img.summary()[:36], due, rev, lv))
            continue
        print("== %s  %s  day=%d" % (name, img.summary(), img.days))
        out = []
        for k, lv, ex, due, rev, cut, pt, ld in rows:
            if lv == 0 and not rev and not cut:
                continue
            out.append("L%d(%s) r%d x%d%s%s%s p%d m%d" % (k, ARC[LINK_ARC[k]][:4], lv, ex, " DUE" if due else "", " REV" if rev else "", " CUT" if cut else "", pt, ld))
        print("   " + " | ".join(out))


if __name__ == "__main__":
    main(sys.argv[1:])
