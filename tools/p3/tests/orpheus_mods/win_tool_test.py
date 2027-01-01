#!/usr/bin/env python3
"""tools/p3/orpheus_mods/win_tool.py without a network, a build or the real package (stand-ins for both):
a bad download does not stay in the cache, and only the listed sources are shipped, not every .py that lies beside them.

    python tools/p3/tests/orpheus_mods/win_tool_test.py [--work DIR]

Exit 0 = both. Nothing outside --work (default: a new temporary folder) is written."""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
TOOL = os.path.join(REPO, "tools", "p3", "orpheus_mods")
sys.dont_write_bytecode = True
sys.path.insert(0, TOOL)
import datafiles  # noqa: E402
import win_tool  # noqa: E402


def bad_download(work):
    """-> problems: a download with other bytes than the pinned ones is refused and not cached, and a later good one is taken"""
    cache = os.path.join(work, "cache")
    cached = os.path.join(cache, win_tool.EMBED)
    good = b"the pinned package"
    served = [b"a page saying: sign in to this network", good]
    os.environ.pop("P4PC_PYTHON_EMBED", None)
    win_tool.EMBED_SHA256 = hashlib.sha256(good).hexdigest()

    def retrieve(url, to):
        with open(to, "wb") as fh:
            fh.write(served.pop(0))

    win_tool.urllib.request.urlretrieve = retrieve
    try:
        win_tool.embed_zip(None, cache)
        return ["a wrong download was accepted"]
    except SystemExit:
        pass
    if os.path.exists(cached):
        return ["a wrong download stayed in the cache"]
    try:
        win_tool.embed_zip(None, cache)
    except SystemExit as e:
        return ["the good download after a wrong one was refused: %s" % e]
    return []


def stray_source(work):
    """-> problems: a script that is not the tool's, beside its sources, is not put into the package"""
    repo = os.path.join(work, "repo")
    src = os.path.join(repo, "tools", "p3", "orpheus_mods")
    shutil.copytree(TOOL, src, ignore=shutil.ignore_patterns("__pycache__"))
    for parts in datafiles.REPO_FILES.values():
        os.makedirs(os.path.dirname(os.path.join(repo, *parts)), exist_ok=True)
        shutil.copyfile(os.path.join(REPO, *parts), os.path.join(repo, *parts))
    with open(os.path.join(src, "stray.py"), "w", encoding="utf-8") as fh:
        fh.write("# somebody's notes\n")
    empty = io.BytesIO()
    zipfile.ZipFile(empty, "w").close()
    embed = os.path.join(work, "embed.zip")
    with zipfile.ZipFile(embed, "w") as z:
        for name in win_tool.FROM_EMBED:
            z.writestr(name, empty.getvalue() if name.endswith(".zip") else b"stand-in")
    starter = os.path.join(work, "starter.exe")
    with open(starter, "wb") as fh:
        fh.write("python312.dll".encode("utf-16-le") + win_tool.FOLDER.encode("utf-16-le"))
    out = os.path.join(work, "out")
    # the copy's win_tool, told the stand-in's sum; check_imports needs the real standard library and is not what is tested here
    code = ("import sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import win_tool; "
            "win_tool.EMBED_SHA256 = win_tool.sha256(sys.argv[2]); win_tool.check_imports = lambda *a: None; "
            "sys.exit(win_tool.main([sys.argv[4], '--starter', sys.argv[3], '--python-embed', sys.argv[2]]))")
    r = subprocess.run([sys.executable, "-c", code, src, embed, starter, out], capture_output=True, text=True)
    if r.returncode != 0:
        return ["win_tool failed: " + (r.stdout + r.stderr)[-600:]]
    shipped = os.listdir(os.path.join(out, win_tool.FOLDER))
    problems = ["stray.py was shipped"] if "stray.py" in shipped else []
    return problems + ["%s was not shipped" % f for f in ("boot.py", "cli.py") if f not in shipped]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="")
    work = ap.parse_args().work or tempfile.mkdtemp(prefix="orpheus-win-tool-")
    os.makedirs(work, exist_ok=True)
    rc = 0
    for name, test in (("a bad download is not cached", bad_download), ("only the listed sources are shipped", stray_source)):
        problems = test(work)
        print("%s win_tool: %s%s" % ("FAIL" if problems else "ok  ", name, ": " + "; ".join(problems) if problems else ""))
        rc |= bool(problems)
    return rc


if __name__ == "__main__":
    sys.exit(main())
