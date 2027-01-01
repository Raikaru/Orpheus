#!/usr/bin/env python3
"""orpheus-mods for Windows players as plain files: no self-unpacking program, no Python to install.

    python tools/p3/orpheus_mods/win_tool.py OUT_DIR --starter BUILD/orpheus-mods.exe [--python-embed ZIP] [--cache DIR]

OUT_DIR gets the two things a Windows package holds beside p3pc.exe:
    orpheus-mods.exe       our own small C program (src/platform/win32/orpheus_mods.c; a 64-bit Windows build of the game builds it too)
    orpheus-mods-files/    from CPython's Windows embeddable package (python.org, pinned below; the files unchanged) what the tool needs, and
                           the tool's sources (boot.py and the modules) and data files as they are in this repository

The embeddable package is --python-embed, else $P4PC_PYTHON_EMBED (ci/Dockerfile puts it in the build image), else it is taken from the cache
folder (--cache, else $P4PC_DL_CACHE, else OUT_DIR/../dl) and downloaded there when it is not there. Its sha256 is checked in every case.
OUT_DIR may hold other files; the two names above must not be there yet. The same inputs give the same files.

The Linux program is still made by freeze.py: python.org has no embeddable package for Linux."""
import argparse
import ast
import hashlib
import os
import sys
import urllib.request
import zipfile

PYTHON = "3.12.10"  # the last 3.12 with Windows downloads; the licence text is third_party/licenses/Python-3.12-LICENSE.txt
EMBED = "python-%s-embed-amd64.zip" % PYTHON
EMBED_URL = "https://www.python.org/ftp/python/%s/%s" % (PYTHON, EMBED)
EMBED_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
# what the tool needs of it: the interpreter, its standard library, the search-path file that keeps it to this folder, the Microsoft C
# runtime it was built with and the licences. No extension module (.pyd) is needed: hashlib has its own SHA code, decimal its Python form
# (fractions, in lower.py); no OpenSSL, no sockets, no python.exe.
FROM_EMBED = ["python312.dll", "python312.zip", "python312._pth", "vcruntime140.dll", "LICENSE.txt"]
STARTER, FOLDER = "orpheus-mods.exe", "orpheus-mods-files"
# modules built into python312.dll that a script may import (the others are in python312.zip or are .pyd files of the list above)
BUILTIN = {"array", "atexit", "binascii", "builtins", "cmath", "errno", "gc", "itertools", "marshal", "math", "mmap", "msvcrt", "nt", "sys",
           "time", "winreg", "zlib"}
HERE = os.path.dirname(os.path.abspath(__file__))


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def embed_zip(given, cache):
    path = given or os.environ.get("P4PC_PYTHON_EMBED")
    if not path:
        path = os.path.join(cache, EMBED)
        if not os.path.isfile(path):
            os.makedirs(cache, exist_ok=True)
            part = path + ".part"
            try:
                urllib.request.urlretrieve(EMBED_URL, part)
            except OSError as e:
                raise SystemExit("win_tool: cannot download %s (%s): run with a network once, or give the file with --python-embed" % (EMBED_URL, e))
            got = sha256(part)
            if got != EMBED_SHA256:  # a cut or wrong download must not become the cached file
                raise SystemExit("win_tool: the download of %s has sha256 %s, not %s: not cached, run again" % (EMBED_URL, got, EMBED_SHA256))
            os.replace(part, path)
    if not os.path.isfile(path):
        raise SystemExit("win_tool: no %s" % path)
    got = sha256(path)
    if got != EMBED_SHA256:
        raise SystemExit("win_tool: %s has sha256 %s, not %s of %s" % (path, got, EMBED_SHA256, EMBED))
    return path


def check_imports(folder, stdlib):
    """every import of the tool's sources must be there on a player's machine: fail the build, not the player"""
    own = sorted(f for f in os.listdir(folder) if f.endswith(".py"))
    missing = []
    for f in own:
        with open(os.path.join(folder, f), "rb") as fh:
            tree = ast.parse(fh.read(), f)
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for name in names:
                top = name.split(".")[0]
                if not (top + ".py" in own or top in BUILTIN or top + ".pyc" in stdlib or top + "/__init__.pyc" in stdlib
                        or top + ".pyd" in FROM_EMBED):
                    missing.append("%s imports %s" % (f, name))
    if missing:
        raise SystemExit("win_tool: not shipped (Python's: add its file to FROM_EMBED; ours: add it to MODULES of freeze.py): " + "; ".join(missing))


def main(argv):
    ap = argparse.ArgumentParser(description="put together orpheus-mods for a Windows package")
    ap.add_argument("out")
    ap.add_argument("--starter", required=True, help="orpheus-mods.exe of a 64-bit Windows build")
    ap.add_argument("--python-embed", help="%s from python.org" % EMBED)
    ap.add_argument("--cache", help="where to keep the download")
    a = ap.parse_args(argv)
    sys.path.insert(0, HERE)
    import datafiles
    from freeze import DATA, MODULES

    out = os.path.abspath(a.out)
    folder = os.path.join(out, FOLDER)
    exe = os.path.join(out, STARTER)
    for p in (exe, folder):
        if os.path.exists(p):
            raise SystemExit("win_tool: %s is there already" % p)
    with open(a.starter, "rb") as fh:
        starter = fh.read()
    dll = "python%s%s.dll" % tuple(PYTHON.split(".")[:2])
    for name in (dll, FOLDER):
        if name.encode("utf-16-le") not in starter:
            raise SystemExit("win_tool: %s does not load %s of %s (orpheus_mods.c and this script must agree)" % (a.starter, name, FOLDER))
    embed = embed_zip(a.python_embed, a.cache or os.environ.get("P4PC_DL_CACHE") or os.path.join(os.path.dirname(out), "dl"))

    os.makedirs(os.path.join(folder, "data"))
    with open(exe, "wb") as fh:
        fh.write(starter)
    with zipfile.ZipFile(embed) as z:
        for name in FROM_EMBED:
            with open(os.path.join(folder, name), "wb") as fh:
                fh.write(z.read(name))
    for name in MODULES + ["boot.py"]:  # listed, so that a stray script in the source folder is not shipped
        with open(os.path.join(HERE, name), "rb") as src, open(os.path.join(folder, name), "wb") as fh:
            fh.write(src.read())
    for name in DATA:
        with open(os.path.join(folder, "data", name), "wb") as fh:
            fh.write(datafiles.read(name))
    with zipfile.ZipFile(os.path.join(folder, dll[:-4] + ".zip")) as z:
        check_imports(folder, set(z.namelist()))

    files = [os.path.join(d, f) for d, _, names in os.walk(folder) for f in names] + [exe]
    print("win_tool: wrote %s and %s/ (%d files, %d bytes; CPython %s; starter sha256 %s)"
          % (STARTER, FOLDER, len(files), sum(os.path.getsize(f) for f in files), PYTHON, sha256(exe)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
