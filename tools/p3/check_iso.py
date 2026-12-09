#!/usr/bin/env python3
"""Check that a disc image is the Persona 3 FES (USA) disc this port expects (the offline form of the loader's identity check).

    python tools/p3/check_iso.py path/to/disc.iso

Reads only the ISO 9660 root directory and the executable in it: the volume carries SLUS_216.21 and the three CVM containers of the kwln mount
list (DATA, BGM, BTL), and the executable's SHA-1 is the retail one (include/p4pc/game_profile.h). Nothing is written.
"""
import hashlib
import struct
import sys

ELF = "SLUS_216.21"
ELF_SHA1 = "3929cd7c02be944f25ec6b924e5f1eab9bc5e9cb"
CVMS = ("DATA.CVM", "BGM.CVM", "BTL.CVM")


def root_entries(f):
    f.seek(16 * 2048)
    pvd = f.read(2048)
    if pvd[1:6] != b"CD001":
        raise SystemExit("not an ISO 9660 volume")
    lba, size = struct.unpack_from("<I", pvd, 156 + 2)[0], struct.unpack_from("<I", pvd, 156 + 10)[0]
    f.seek(lba * 2048)
    data = f.read(size)
    out, o = {}, 0
    while o < len(data):
        n = data[o]
        if n == 0:
            o = (o // 2048 + 1) * 2048
            continue
        name_len = data[o + 32]
        name = data[o + 33:o + 33 + name_len].decode("latin-1").split(";")[0]
        out[name] = struct.unpack_from("<I", data, o + 2)[0], struct.unpack_from("<I", data, o + 10)[0]
        o += n
    return out


def main():
    with open(sys.argv[1], "rb") as f:
        entries = root_entries(f)
        problems = []
        for name in (ELF,) + CVMS:
            if name not in entries:
                problems.append(f"{name} is not in the disc root")
        if ELF in entries:
            lba, size = entries[ELF]
            f.seek(lba * 2048)
            sha1 = hashlib.sha1(f.read(size)).hexdigest()
            print(f"{ELF}: {size} bytes, SHA-1 {sha1}")
            if sha1 != ELF_SHA1:
                problems.append(f"{ELF} is not the retail executable (SHA-1 {sha1}, expected {ELF_SHA1})")
        for name in CVMS:
            if name in entries:
                print(f"{name}: {entries[name][1]} bytes")
    if problems:
        raise SystemExit("not the Persona 3 FES (USA) disc: " + "; ".join(problems))
    print("Persona 3 FES (USA): identity check passed")


if __name__ == "__main__":
    main()
