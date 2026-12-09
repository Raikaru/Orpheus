#!/usr/bin/env python3
"""lsync.py: make a directory hold exactly the files of a commit (`lbuild.sh --head`), changing only the files whose content differs.

  python lsync.py --repo DIR [--rev REV] --dest DIR

What goes: the tracked files of REV (what `git archive REV` holds: the committed tree, read from the object database, so uncommitted work of other users
or of the same worktree stays out), plus the decomp submodule's files at the commit REV pins (taken from the submodule's own repository under REPO/decomp).
Files are compared by SHA-1 with the ones already in --dest and only differing or missing files are written (so they get the current time as mtime and
unchanged ones keep theirs: ninja rebuilds exactly what changed); files of --dest that are not in the commit are deleted. Nothing outside --dest is touched.
Text has the line ends git's attributes give an archive (LF)."""
import argparse
import hashlib
import io
import os
import subprocess
import sys
import tarfile


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, stdout=subprocess.PIPE).stdout


def tar_files(repo, rev):
    """{relative path: bytes} of git archive REV"""
    out = {}
    with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", "--format=tar", rev))) as tf:
        for m in tf:
            if m.isfile():
                out[m.name] = tf.extractfile(m).read()
            elif m.issym():
                out[m.name] = None   # symlinks do not exist in these trees
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--dest", required=True)
    a = ap.parse_args()
    files = {k: v for k, v in tar_files(a.repo, a.rev).items() if v is not None}
    # the decomp submodule: the commit the superproject pins
    tree = git(a.repo, "ls-tree", a.rev, "decomp").decode().split()
    if tree and tree[0] == "160000":
        sub = os.path.join(a.repo, "decomp")
        pinned = tree[2]
        try:
            for k, v in tar_files(sub, pinned).items():
                if v is not None:
                    files["decomp/" + k] = v
        except subprocess.CalledProcessError:
            sys.exit(f"lsync: the decomp submodule at {sub} does not have its pinned commit {pinned[:12]} (git submodule update --init decomp)")
    dest = os.path.abspath(a.dest)
    os.makedirs(dest, exist_ok=True)
    wrote = same = 0
    for rel, data in files.items():
        p = os.path.join(dest, rel)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                if hashlib.sha1(f.read()).digest() == hashlib.sha1(data).digest():
                    same += 1
                    continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        wrote += 1
    wanted = set(files)
    removed = 0
    for root, dirs, names in os.walk(dest):
        for n in names:
            p = os.path.join(root, n)
            rel = os.path.relpath(p, dest).replace(os.sep, "/")
            if rel not in wanted:
                os.remove(p)
                removed += 1
    print(f"lsync: {a.rev} -> {dest}: {len(files)} files, {wrote} written, {same} unchanged, {removed} removed")


if __name__ == "__main__":
    main()
