#!/usr/bin/env python3
"""osync.py: send an Orpheus tree to a remote directory, changed files only (an rsync stand-in: Windows has no rsync).

  python osync.py --host <build-host> --dest orpheus/src [--repo DIR] [--head] [--decomp-dir DIR]

What goes: the repo's tracked and untracked-but-not-ignored files (the working tree, default) or the files of HEAD (--head: what a
`git archive HEAD` holds, read from the object database, so uncommitted work of other users is not in it), plus the decomp submodule
under decomp/ (its working tree, or with --head its commit pinned by the superproject). Text files are sent with LF line ends (what
.gitattributes `* text=auto eol=lf` makes of them at commit time). Never sent: .git, ignored files, anything outside the file list.

Files are compared by SHA-1 of content against the remote tree (sha1sum there), so only differing files cross the wire and the
extracted files get the current time as mtime (tar -m): ninja sees exactly the changed files as newer, whichever way the tree moved.
Remote-only files below --dest are deleted. --dest is relative to the remote home. Nothing is touched outside it.
"""
import argparse
import hashlib
import io
import os
import subprocess
import sys
import tarfile
import time


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def git_z(repo, *args):
    out = subprocess.run(["git", "-C", repo, *args], check=True, stdout=subprocess.PIPE).stdout
    return [p.decode("utf-8") for p in out.split(b"\0") if p]


class Source:
    """name -> loader() returning the bytes to send"""

    def __init__(self):
        self.files = {}

    def add_worktree(self, repo, prefix, skip_dirs):
        names = set(git_z(repo, "ls-files", "-z", "-c", "-o", "--exclude-standard"))
        for n in sorted(names):
            p = os.path.join(repo, n)
            if n in skip_dirs or os.path.isdir(p) or not os.path.exists(p):
                continue
            self.files[prefix + n] = (lambda p=p: open(p, "rb").read())

    def add_commit(self, repo, rev, prefix, skip_paths):
        # git ls-tree -r -z: "<mode> SP <type> SP <sha> TAB <path>"
        out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-z", rev], check=True, stdout=subprocess.PIPE).stdout
        ents = []
        for rec in out.split(b"\0"):
            if not rec:
                continue
            meta, path = rec.split(b"\t", 1)
            mode, typ, sha = meta.decode().split()
            if typ != "blob" or path.decode() in skip_paths:
                continue
            ents.append((path.decode("utf-8"), sha))
        for path, sha in ents:
            self.files[prefix + path] = (lambda sha=sha, repo=repo: git_blob(repo, sha))


_batch = {}


def git_blob(repo, sha):
    p = _batch.get(repo)
    if p is None:
        p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        _batch[repo] = p
    p.stdin.write(sha.encode() + b"\n")
    p.stdin.flush()
    head = p.stdout.readline().split()
    size = int(head[2])
    data = p.stdout.read(size)
    p.stdout.read(1)
    return data


def normalize(data):
    """LF for text (git's text=auto: a NUL in the first 8000 bytes means binary)."""
    if b"\r\n" in data and b"\0" not in data[:8000]:
        return data.replace(b"\r\n", b"\n")
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--dest", required=True, help="remote directory relative to the remote home")
    ap.add_argument("--repo", default=os.environ.get("ORPHEUS_REPO"), help="the checkout (default $ORPHEUS_REPO)")
    ap.add_argument("--head", action="store_true", help="send the committed tree (HEAD), not the working tree")
    ap.add_argument("--rev", default="HEAD", help="with --head: the commit (default HEAD)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--nice", default="15")
    a = ap.parse_args()
    if not a.repo:
        ap.error("--repo or ORPHEUS_REPO is required")

    t0 = time.time()
    src = Source()
    decomp = os.path.join(a.repo, "decomp")
    if a.head:
        pin = subprocess.run(["git", "-C", a.repo, "rev-parse", a.rev + ":decomp"], check=True, stdout=subprocess.PIPE).stdout.decode().strip()
        src.add_commit(a.repo, a.rev, "", {"decomp"})
        src.add_commit(decomp, pin, "decomp/", set())
        what = "commit %s (decomp %s)" % (subprocess.run(["git", "-C", a.repo, "rev-parse", "--short", a.rev], check=True, stdout=subprocess.PIPE).stdout.decode().strip(), pin[:7])
    else:
        src.add_worktree(a.repo, "", {"decomp"})
        src.add_worktree(decomp, "decomp/", set())
        what = "working tree (decomp %s)" % subprocess.run(["git", "-C", decomp, "rev-parse", "--short", "HEAD"], check=True, stdout=subprocess.PIPE).stdout.decode().strip()

    # local content hashes (text normalised)
    local = {}
    for name in sorted(src.files):
        data = normalize(src.files[name]())
        local[name] = hashlib.sha1(data).hexdigest()
    t_hash = time.time()

    # remote hashes
    ssh = ["ssh", "-o", "BatchMode=yes", a.host]
    remote_cmd = ("mkdir -p '{d}' && cd '{d}' && find . -type f -print0 | xargs -0 -r nice -n {n} sha1sum").format(d=a.dest, n=a.nice)
    out = subprocess.run(ssh + [remote_cmd], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8", "surrogateescape")
    remote = {}
    for line in out.splitlines():
        h, _, p = line.partition("  ")
        if p.startswith("./"):
            remote[p[2:]] = h
    t_rem = time.time()

    send = [n for n in sorted(local) if remote.get(n) != local[n]]
    gone = [n for n in sorted(remote) if n not in local]
    nbytes = 0
    print("osync: %s -> %s:%s: %d files, %d to send, %d to delete (hash %.1fs, remote list %.1fs)"
          % (what, a.host, a.dest, len(local), len(send), len(gone), t_hash - t0, t_rem - t_hash), flush=True)
    if a.dry_run:
        for n in send[:50]:
            print("  send", n)
        for n in gone[:50]:
            print("  delete", n)
        return 0

    if send:
        p = subprocess.Popen(ssh + ["cd '%s' && nice -n %s tar -xzmf - --no-same-owner" % (a.dest, a.nice)], stdin=subprocess.PIPE)
        now = time.time()
        with tarfile.open(fileobj=p.stdin, mode="w|gz", compresslevel=3) as tar:
            for n in send:
                data = normalize(src.files[n]())
                ti = tarfile.TarInfo(n)
                ti.size = len(data)
                ti.mtime = now
                ti.mode = 0o755 if data[:2] == b"#!" else 0o644
                tar.addfile(ti, io.BytesIO(data))
                nbytes += len(data)
        p.stdin.close()
        if p.wait() != 0:
            print("osync: remote tar failed", file=sys.stderr)
            return 1
    if gone:
        p = subprocess.Popen(ssh + ["cd '%s' && xargs -0 rm -f -- && find . -depth -mindepth 1 -type d -empty -delete" % a.dest], stdin=subprocess.PIPE)
        p.communicate(b"\0".join(n.encode("utf-8", "surrogateescape") for n in gone) + b"\0")
        if p.returncode != 0:
            print("osync: remote delete failed", file=sys.stderr)
            return 1
    print("osync: sent %d files (%.1f MB uncompressed), deleted %d, total %.1fs" % (len(send), nbytes / 1e6, len(gone), time.time() - t0), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
