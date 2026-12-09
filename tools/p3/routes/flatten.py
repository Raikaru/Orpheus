#!/usr/bin/env python3
"""Flatten an input script (docs/p3/INPUT-SCRIPTS.md): replace every `include PATH` line (PATH relative to the including file) by the file's lines.

The game reads one file (P4PC_INPUT_SCRIPT); a run on another host (rrun.sh) ships that one file. Both run wrappers (tools/p3/local/lrun.sh,
tools/p3/remote/rrun.sh) call this when P4PC_INPUT_SCRIPT names a file.

    python flatten.py ROUTE [OUT]       (no OUT: standard output)

Parameters and the project's labels (an earlier batch: a retry loop whose attempts differ):
    include FILE NAME=VALUE ...         the included file (and what it includes) reads `$NAME` as VALUE (a number or a word); an unset `$NAME` is an error
    default NAME VALUE                  a line of a file: `$NAME` is VALUE from here on (in this file and what it includes) unless an include line or ROUTE_PARAMS already gave it a value
    ROUTE_PARAMS="NAME=VALUE ..."       (environment) the same parameters for the top-level file: a sweep runs one route with another value per run
    goto ^LABEL, else=^LABEL            a label of the file that included this one (`label LABEL` there): an included fragment can leave to its includer's `retry` / `done`
    {A+B-C}                             (w3routes) integer sums of numbers, after `$NAME` is replaced: `teleport {$X+90} 3 $Z` is a standing point 90 units beside the NPC at ($X, $Z)
"""
import os
import re
import sys
from pathlib import Path


COUNTER = [0]
SUM = re.compile(r"\{\s*(-?\d+(?:\s*[-+]\s*\d+)*)\s*\}")   # {A+B-C}: digits and + / - only, nothing else is evaluated


def _sum(m):
    return str(sum(int(x.replace(" ", "")) for x in re.findall(r"[-+]?\s*\d+", m.group(1))))


def flatten(path, seen=(), params=None, parent=None):
    """The lines of PATH with its includes resolved. `label X` / `goto X ...` are local to one inclusion of a file: they become X@N (N unique per inclusion), so a fragment can be included many times.
    `$NAME` is replaced by the include line's NAME=VALUE (also in the files it includes); `^X` names the label X of the including file (its inclusion number `parent`)."""
    params = dict(params or {})
    path = Path(path).resolve()
    if path in seen:
        raise SystemExit(f"flatten: include cycle at {path}")
    COUNTER[0] += 1
    inst = COUNTER[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    labels = {ln.strip().split()[1] for ln in lines if ln.strip().startswith("label ") and len(ln.split()) > 1}
    out = [f"# ---- {path.name}"]
    for n, line in enumerate(lines, 1):
        if "$" in line:
            code, hash_, comment = line.partition("#")
            for k in sorted(params, key=len, reverse=True):
                code = code.replace("$" + k, str(params[k]))
            if "$" in code:
                raise SystemExit(f"flatten: {path}:{n}: unset parameter in: {line.strip()}")
            line = code + hash_ + comment
        if "{" in line:
            code, hash_, comment = line.partition("#")
            line = SUM.sub(_sum, code) + hash_ + comment
        t = line.strip()
        parts = t.split()
        if parts and parts[0] == "default":
            if len(parts) < 3:
                raise SystemExit(f"flatten: {path}:{n}: default NAME VALUE")
            params.setdefault(parts[1], parts[2])
            out.append("# " + t)
            continue
        if parent is not None and parts and parts[0] not in ("log",) and any(p.startswith("^") or p.startswith("else=^") for p in parts[1:]):
            line = " ".join(parts[:1] + [(f"{p[0]}{p[1:]}@{parent}" if p.startswith("^") else (f"else={p[6:]}@{parent}" if p.startswith("else=^") else p)) for p in parts[1:]])
            line = line.replace("^", "")
            t = line
            parts = t.split()
        if parts and parts[0] in ("label", "goto") and len(parts) > 1 and parts[1] in labels:
            parts[1] = f"{parts[1]}@{inst}"
            line = " ".join(parts)
            t = line
        if parts and parts[0] not in ("label", "log") and any(p.startswith("else=") and p[5:] in labels for p in parts):
            # `wait ... else=LABEL` (a timeout target) is local to the inclusion as well
            parts = [f"else={p[5:]}@{inst}" if p.startswith("else=") and p[5:] in labels else p for p in parts]
            line = " ".join(parts)
            t = line
        if t.startswith("include "):
            args = t[8:].split("#")[0].split()
            inc = (path.parent / args[0]).resolve()
            if not inc.is_file():
                raise SystemExit(f"flatten: {path}:{n}: no such file {inc}")
            sub = dict(params)
            for a in args[1:]:
                if "=" not in a:
                    raise SystemExit(f"flatten: {path}:{n}: bad include argument {a!r} (NAME=VALUE)")
                sub[a.split("=", 1)[0]] = a.split("=", 1)[1]
            out.extend(flatten(inc, seen + (path,), sub, inst))
        else:
            out.append(line)
    out.append(f"# ---- end {path.name}")
    return out


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    top = {}
    for kv in os.environ.get("ROUTE_PARAMS", "").split():
        if "=" not in kv:
            raise SystemExit(f"flatten: bad ROUTE_PARAMS entry {kv!r} (NAME=VALUE)")
        top[kv.split("=", 1)[0]] = kv.split("=", 1)[1]
    text = "\n".join(flatten(sys.argv[1], (), top)) + "\n"
    if len(sys.argv) == 3:
        Path(sys.argv[2]).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
