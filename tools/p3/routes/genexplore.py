"""genexplore.py OUT FIELD [--d N] [--skip ID,ID..] [--only boxes|npcs] [--last ID,ID..]

The talk-to-everything body of a field scene for a route (w4routes). Reads the scene dump of a run with P4PC_SCENE_LOG=1 (OUT: the run's stdout; the dump is printed when the hero has updated once in the scene,
so a probe nudges the d-pad after arriving) and prints, for the LAST dump of the field FIELD (f007_003 ...), one line per thing to try, each an `include lib/w4_talk_npc.route X= Y= Z= D=` (which stands beside the
point, faces the four directions in turn until the event task shows a prompt, presses Cross and plays the pages; a thing that is not there leaves `log W4 npc-missing`):
  the NPCs (type-3 resources: position at the dump), then the `mode 1` hit boxes with a script (a shop's door, a machine, a bed, a room door: box id 0x3400 + table row, its centre) in table order;
  the boxes of the table without a script or with `mode 0` (stairs, scene changes, the Town Map gate) are NOT emitted: the route writes them by hand, last, since they leave the scene.
--skip ID,ID  leaves out boxes by id (hex, e.g. 3405) or NPCs by resource id (0c04); --last ID,..  puts those boxes after the others (the ones that change the scene).
Prints the table as comment lines first (`# TBL ...`) so the generated route documents what it tried.
"""
import re
import sys


def main():
    sys.stdout.reconfigure(newline="\n")   # LF on Windows too: the lines go into route files
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    path, field = a[0], a[1]
    d = 90
    skip = set()
    last = []
    only = None
    i = 2
    while i < len(a):
        if a[i] == "--d":
            d = int(a[i + 1]); i += 2
        elif a[i] == "--skip":
            skip = set(x.lower() for x in a[i + 1].split(",")); i += 2
        elif a[i] == "--last":
            last = [x.lower() for x in a[i + 1].split(",")]; i += 2
        elif a[i] == "--only":
            only = a[i + 1]; i += 2
        else:
            raise SystemExit("bad argument " + a[i])
    block = None
    cur = None
    blocks = {}
    for l in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"\[scene flip=(\d+) mgr=\w+ field=(f\d+_\d+)\]", l)
        if m:
            cur = m.group(2)
            blocks[cur] = dict(tbl=[], hit={}, npc=[])
            continue
        if cur is None:
            continue
        b = blocks[cur]
        m = re.match(r"\[scene TBL (\d+)\] flags=\[([^\]]*)\] mode=(\d+) prompt=(\d+) bgm=-?\d+ script=\d+\((\w*)\) dest=(\d+/\d+/\d+) npc=\S+ snd=\S+ area=(\d+)", l)
        if m:
            b["tbl"].append((int(m.group(1)), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6), int(m.group(7)), m.group(2).strip()))
            continue
        m = re.match(r"\[scene HIT t=13 id=(\w+)\] center=\(([-\d]+),([-\d]+),([-\d]+)\)", l)
        if m:
            b["hit"][m.group(1).lower()] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
            continue
        m = re.match(r"\[scene RES t=3 id=(\w+)\] at \(([-\d]+),([-\d]+),([-\d]+)\)", l)
        if m:
            b["npc"].append((m.group(1).lower(), int(m.group(2)), int(m.group(3)), int(m.group(4))))
    if field not in blocks:
        raise SystemExit("no dump of %s in %s (have %s)" % (field, path, ", ".join(blocks)))
    b = blocks[field]
    print("# %s: %d table rows, %d NPCs (genexplore.py of the scene dump)" % (field, len(b["tbl"]), len(b["npc"])))
    for (n, mode, prompt, script, dest, area, flags) in b["tbl"]:
        print("# TBL %d %s mode %d prompt %d area %d%s%s" % (n, script or "-", mode, prompt, area, "" if dest == "0/0/0" else " -> " + dest, " flags[%s]" % flags if flags else ""))
    if only != "boxes":
        for (rid, x, y, z) in b["npc"]:
            if rid in skip:
                continue
            print("include lib/w4_talk_npc.route X=%d Y=%d Z=%d D=%d    # NPC %s" % (x, y, z, d, rid))
    if only != "npcs":
        order = []
        for (n, mode, prompt, script, dest, area, flags) in b["tbl"]:
            bid = "%04x" % (0x3400 + n)
            if bid in skip or mode != 1 or not script or dest != "0/0/0":
                continue
            order.append((n, bid, script))
        order.sort(key=lambda t: (t[1] in last, t[0]))
        for (n, bid, script) in order:
            if bid not in b["hit"]:
                continue
            x, y, z = b["hit"][bid]
            print("include lib/w4_talk_npc.route X=%d Y=%d Z=%d D=%d    # box %s %s" % (x, y, z, d, bid, script))


if __name__ == "__main__":
    main()
