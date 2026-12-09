#!/usr/bin/env python3
"""scenelist.py STATE.p2s|DUMP.bin : the loaded scene's hit boxes and the hero, read out of RAM (the same walk p3_addr.c p4pc_scene_dump makes in the port, P4PC_SCENE_LOG=1).

Prints the hero position and, for every type-13 / type-21 resource of the scene manager (MtScene.resManager + 4 * type = list head, next at +0xf8), its id (hex, as the routes'
`teleport hit ID` takes it), centre and the x / z range of its four corner points: where a retail walk has to go to stand in the sheet, a door or a stair. Offsets are the
port's (p3_addr.c): +4 position, +0x104 centre, +0x11c + 12 * i corners; the decomp does not name these resource structs yet.
"""
import struct, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2s


def f3(r, a):
    return struct.unpack_from("<fff", r.d, a)


def scene_boxes(r):
    sc = r.u32(p2s.F.sym("gMtScene"))
    if not sc:
        return []
    mgr = r.u32(sc + p2s.F.field("MtScene", "resManager")["off"])
    out = []
    for t in (13, 21):
        h = r.u32(mgr + 4 * t)
        n = 0
        while 0x100000 <= h < p2s.EE - 0x200 and n < 300:
            tid = r.u16(h)
            c = f3(r, h + 0x104)
            corners = [f3(r, h + 0x11c + 12 * i) for i in range(4)]
            xs, zs = [p[0] for p in corners], [p[2] for p in corners]
            out.append({"type": t, "id": tid, "center": c, "x": (min(xs), max(xs)), "z": (min(zs), max(zs))})
            h = r.u32(h + 0xf8)
            n += 1
    return out


def main():
    for path in sys.argv[1:]:
        r = p2s.Ram.load(path)
        print(os.path.basename(path), p2s.summary(r))
        hp = p2s.heropos(r)
        print("  hero", "(%.1f, %.1f, %.1f)" % hp[:3] if hp else None)
        for b in scene_boxes(r):
            print("  t=%d id=%04x center=(%.0f,%.0f,%.0f) x=%.0f..%.0f z=%.0f..%.0f" % (b["type"], b["id"], *b["center"], *b["x"], *b["z"]))


if __name__ == "__main__":
    main()
