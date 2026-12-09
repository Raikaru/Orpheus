#!/usr/bin/env python3
"""lcc.py: the compiler launcher of lbuild.sh builds (CMAKE_<LANG>_COMPILER_LAUNCHER = python lcc.py [ccache]): compile through the canonical paths.

    lcc.py [ccache] <compiler> <args...>

lbuild.sh points two junctions, <local>/cc/src and <local>/cc/build, at the tree and the build directory it builds (the build lock is held), and puts the pairs
`real path=canonical path` in P3W_CC_MAP and the canonical build directory in P3W_CC_CWD. This launcher rewrites every argument of the compile command (the real source tree
and build directory become the canonical ones) and runs it in the canonical build directory, so that the compiler, its debug info, __FILE__ and the compiler cache (ccache, which
hashes the command line and the preprocessed text) see the same paths for every worktree: the same sources give the same hash and the same object whichever worktree compiles them.
Only the compile step sees the junctions: CMake, ninja and the generator scripts keep the real paths (they resolve links and would not agree with the canonical ones). The
dependency file the compile wrote (-MF) is rewritten back to real paths afterwards, so that ninja's dependency graph names the real files. Without P3W_CC_MAP (a build not made
by lbuild.sh) the command is run as it is."""
import os
import re
import subprocess
import sys


def load_map():
    """([(compiled regex of the real path, canonical path)], canonical build directory) from the environment; ([], '') when not set."""
    pairs = []
    for item in os.environ.get("P3W_CC_MAP", "").split("|"):
        if "=" not in item:
            continue
        real, canon = item.split("=", 1)
        parts = real.replace("\\", "/").rstrip("/").split("/")
        # the real path in either slash style, not as the beginning of a longer name (an earlier batch / an earlier batch)
        pairs.append((re.compile(r"[\\/]{1,2}".join(re.escape(p) for p in parts) + r"(?![\w.\-])", re.I), canon.replace("\\", "/").rstrip("/"), real.replace("\\", "/").rstrip("/")))
    return pairs, os.environ.get("P3W_CC_CWD", "")


def to_canon(text, pairs):
    for rx, canon, _ in pairs:
        text = rx.sub(lambda m, c=canon: c, text)
    return text


def to_real(text, pairs):
    for rx, canon, real in pairs:
        text = re.sub(r"[\\/]{1,2}".join(re.escape(p) for p in canon.split("/")) + r"(?![\w.\-])", lambda m, r=real: r, text, flags=re.I)
    return text


def unmap_depfile(path, pairs):
    """Rewrite the dependency file's canonical paths to the real ones (a new file moved over the old one: a cached copy of it may be a hard link)."""
    try:
        with open(path, "rb") as f:
            old = f.read().decode("latin-1")
    except OSError:
        return
    new = to_real(old, pairs)
    if new != old:
        tmp = path + ".lcc"
        with open(tmp, "wb") as f:
            f.write(new.encode("latin-1"))
        os.replace(tmp, path)


def main():
    cmd = sys.argv[1:]
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    pairs, cwd = load_map()
    if not pairs or not cwd or not os.path.isdir(cwd):
        sys.exit(subprocess.call(cmd))
    cmd = [to_canon(a, pairs) for a in cmd]
    rc = subprocess.call(cmd, cwd=cwd)
    if rc == 0 and "-MF" in cmd and cmd.index("-MF") + 1 < len(cmd):
        unmap_depfile(os.path.join(cwd, cmd[cmd.index("-MF") + 1]), pairs)
    sys.exit(rc)


if __name__ == "__main__":
    main()
