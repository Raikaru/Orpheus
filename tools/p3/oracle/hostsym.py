#!/usr/bin/env python3
"""hostsym.py: host addresses of the port binary (a non-PIE i386 ELF: the addresses a run prints, e.g. the `caller=` of the `DatRand` log lines) -> function + offset, from the binary's symbol table.

    hostsym.py BINARY ADDR...            (hex)
Importable: HostSyms(binary).name(addr). Needs llvm-nm or nm on the PATH (or ORACLE_NM).
"""
import bisect, os, subprocess, sys


class HostSyms:
    def __init__(self, binary):
        nm = os.environ.get("ORACLE_NM") or next((c for c in ("llvm-nm", "nm") if subprocess.run([c, "--version"], capture_output=True).returncode == 0), None)
        if nm is None:
            raise SystemExit("hostsym: no llvm-nm / nm")
        out = subprocess.run([nm, "-n", "--defined-only", binary], capture_output=True, text=True).stdout
        self.syms = []
        for ln in out.splitlines():
            t = ln.split()
            if len(t) == 3 and t[1] in "tTwW":
                self.syms.append((int(t[0], 16), t[2]))
        self.keys = [s[0] for s in self.syms]

    def name(self, a):
        i = bisect.bisect_right(self.keys, a) - 1
        return "%s+0x%x" % (self.syms[i][1], a - self.syms[i][0]) if i >= 0 else "?"


if __name__ == "__main__":
    h = HostSyms(sys.argv[1])
    for x in sys.argv[2:]:
        print(x, h.name(int(x, 16)))
