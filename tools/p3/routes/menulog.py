#!/usr/bin/env python3
"""menulog.py OUT [FIRST LAST]: the battle command menu's rows of a P4PC_INPUT_STATE_LOG=1 run (docs/p3/INPUT-SCRIPTS.md "The battle command menu"): one line per state change with
the flip, menu=state/sub/flags/unk4, wheel, skill=row:id, item=row:id, pers=row:id, turn, tgt=charId/count, ready and the battle's action-state set."""
import re
import sys

pat = re.compile(r"^\[state flip=(\d+) .*?battle=(\d+)/([0-9a-f]+) .*? menu=(\S+) wheel=(\d+) skill=(\S+) item=(\S+) pers=(\S+) turn=(-?\d+) tgt=(\S+) ready=(\d) party(.*?) L154")


def main():
    path = sys.argv[1]
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else 1 << 60
    for line in open(path, encoding="utf-8", errors="replace"):
        m = pat.match(line)
        if not m:
            continue
        flip = int(m.group(1))
        if lo <= flip <= hi:
            print(f"{flip:7d} act={m.group(3):>8} menu={m.group(4):<16} wheel={m.group(5)} skill={m.group(6):<7} item={m.group(7):<9} pers={m.group(8):<8} turn={m.group(9):>2} tgt={m.group(10):<6} ready={m.group(11)} party{m.group(12)}")


if __name__ == "__main__":
    main()
