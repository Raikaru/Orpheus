#!/usr/bin/env python3
"""ziprange.py URL REGEX [OUTDIR]: list (and extract) the members of a remote zip whose names match REGEX, through HTTP range requests (curl -r): only the central directory and the
matching members are transferred. How the community saves of docs/p3/SAVE-IMPORT.md were taken out of the 1.8 GB `ps2_savegames.zip` of the Internet Archive item
`gamefaqs_savegames` without downloading it:

    python tools/p3/ziprange.py https://archive.org/download/gamefaqs_savegames/ps2_savegames.zip "^Persona 3_? ?Fes/|^Persona 3/" <<community-saves>>/raw

Needs `curl` and the server's range support (the zip's bytes are CRC-checked by zipfile on extraction). Nothing game-owned is kept in a repo: the output directory is private.
"""
import io
import re
import subprocess
import sys
import zipfile


class HttpFile(io.RawIOBase):
    """A read-only seekable file over HTTP range requests (via curl, which uses the system's certificate store)."""

    def __init__(self, url):
        h = subprocess.run(["curl", "-sIL", "-m", "60", url], capture_output=True, text=True).stdout
        sizes = re.findall(r"(?im)^content-length:\s*(\d+)", h)
        if not sizes:
            raise SystemExit("ziprange: no Content-Length from %s" % url)
        self.size = int(sizes[-1])
        locs = re.findall(r"(?im)^location:\s*(\S+)", h)
        self.url = locs[-1] if locs else url
        self.pos = 0
        self.requests = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def read(self, n=-1):
        n = self.size - self.pos if n is None or n < 0 else min(n, self.size - self.pos)
        if n <= 0:
            return b""
        data = subprocess.run(["curl", "-sL", "-m", "300", "-r", "%d-%d" % (self.pos, self.pos + n - 1), self.url], capture_output=True).stdout
        if len(data) != n:
            raise SystemExit("ziprange: short range read (%d of %d bytes at %d)" % (len(data), n, self.pos))
        self.requests += 1
        self.pos += n
        return data

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    hf = HttpFile(argv[1])
    zf = zipfile.ZipFile(io.BufferedReader(hf, 1 << 16))
    pat = re.compile(argv[2], re.I)
    hits = [i for i in zf.infolist() if pat.search(i.filename)]
    print("%d members, %d match (%d range requests so far)" % (len(zf.namelist()), len(hits), hf.requests))
    for i in hits:
        print("%9d %s" % (i.file_size, i.filename))
        if len(argv) > 3 and not i.is_dir():
            zf.extract(i, argv[3])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
