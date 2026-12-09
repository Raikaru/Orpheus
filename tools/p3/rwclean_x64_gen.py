#!/usr/bin/env python3
"""The x86-64 build of Izanagi's RenderWare clean layer: the layer's sources as units of a small generation directory of their own (docs/p3/RWCLEAN.md "x64").

In the 64-bit model every unit is rewritten (tools/port64/unit64.py, gptr_rewrite.py: pointers in guest memory are 4-byte guest words, retail data is reached by its address) before it
is compiled. The P4 RenderWare library's units are rewritten that way from `<gen>/p4rw/decomp`; the layer's six sources (and rwc.h and the Persona 3 binding header) are not part of that
mirror, and a mirror run deletes what it does not own, so they get a generation directory beside it:

    <out>/decomp/src/rwclean/{rwc.h, rwc_*.c, bind/p3.h}   the pin's files with LF line ends (and config/rwclean/bind/p3.h): only the files whose bytes changed are rewritten
    <out>/units.txt                                        one `<unit path>|<flags>` line per source: the flags of the library's units, and -DRWC_BIND_HEADER="bind/p3.h"

    rwclean_x64_gen.py --izanagi PIN --units <p4rw gen>/units.txt --out OUT --bind config/rwclean/bind/p3.h --sources src/rwclean/rwc_vector.c,...

Prints the unit paths, one per line (relative to <out>/decomp: `src/rwclean/rwc_vector.c`).
"""
import argparse
import sys
from pathlib import Path


def write_if_changed(path, data):
    path = Path(path)
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--izanagi", required=True, help="the checkout at config/rwclean_pin.txt")
    ap.add_argument("--units", required=True, help="the units.txt of the P4 library's generation directory (the flags of one of its units are used)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--bind", required=True, help="config/rwclean/bind/p3.h")
    ap.add_argument("--sources", required=True, help="comma-separated, relative to the checkout: src/rwclean/rwc_vector.c,...")
    ap.add_argument("--port-dir", default="", help="config/rwclean/port: the port's variants of pinned files (by file name) are used in place of the pin's; empty: the pin's files")
    a = ap.parse_args()
    iz, out = Path(a.izanagi), Path(a.out).resolve()
    sources = [s for s in a.sources.split(",") if s]
    lf = lambda b: b.replace(b"\r\n", b"\n")
    root = out / "decomp"
    port = Path(a.port_dir) if a.port_dir else None
    for s in sources:
        variant = port / Path(s).name if port else None
        write_if_changed(root / s, lf((variant if variant is not None and variant.is_file() else iz / s).read_bytes()))
    write_if_changed(root / "src/rwclean/rwc.h", lf((iz / "src/rwclean/rwc.h").read_bytes()))
    write_if_changed(root / "src/rwclean/bind/p3.h", lf(Path(a.bind).read_bytes()))
    first = next(l for l in Path(a.units).read_text(encoding="utf-8").splitlines() if "|" in l)
    path, flags = first.split("|", 1)
    lib_gen = path.split("/decomp/")[0]
    flags = flags.replace(lib_gen, out.as_posix())
    lines = [f"{(root / s).as_posix()}|{flags}\t-DRWC_BIND_HEADER=\"bind/p3.h\"" for s in sources]
    write_if_changed(out / "units.txt", ("\n".join(lines) + "\n").encode("utf-8"))
    sys.stdout.write("".join(s + "\n" for s in sources))


if __name__ == "__main__":
    main()
