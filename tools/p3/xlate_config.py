#!/usr/bin/env python3
"""Translate Izanagi's address-keyed config rows to Persona 3 with the identical-twin map.

    python tools/p3/xlate_config.py <izanagi>/config/native_names.txt config/native_names.txt [--min-rows]

Rows are `0xADDR name  # evidence` (native_names, unbound_natives). The address maps through the code twin map (identical twins whose P3 target is
claimed by one P4 function only); a row without a twin is dropped and listed on stderr. The generator (tables step) validates the survivors: a row whose
name is not a compiled function in this build fails there and is removed by tools/p3/prune_config.py.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retarget  # noqa: E402


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    code, _ = retarget.load_map()
    out, dropped = [], []
    header = [l for l in src.read_text().splitlines() if l.startswith("#")][:0]
    for line in src.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        m = re.match(r"^(0x[0-9A-Fa-f]{1,8})\s+(\S+)(.*)$", line)
        if not m:
            continue
        a4 = int(m.group(1), 16)
        a3 = code.get(a4)
        if a3 is None:
            dropped.append(line.split("#")[0].strip())
            continue
        out.append(f"0x{a3:08X} {m.group(2)}  # P3 twin of P4 {m.group(1)}{m.group(3).replace('  #', ' |', 1) if m.group(3) else ''}")
    dst.write_text("# Translated from Izanagi's " + src.name + " through the identical-twin map (tools/p3/xlate_config.py).\n" + "\n".join(out) + "\n", newline="\n")
    print(f"{src.name}: {len(out)} rows translated, {len(dropped)} without an identical twin", file=sys.stderr)
    for d in dropped:
        print("  dropped:", d, file=sys.stderr)


if __name__ == "__main__":
    main()
