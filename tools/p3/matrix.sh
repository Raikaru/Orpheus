#!/bin/bash
# matrix.sh: the proof matrix of Orpheus (tools/p3/matrix.py; docs/p3/REMOTE.md "Proof matrix"): builds a commit (and a control) for Linux, win32 and win64 on the remote hosts, runs a
# route set on every target and writes one table. `matrix.sh --help` lists the options. Exit code: 0 PASS, 1 FAIL, 2 INCOMPLETE.
exec python "$(dirname "${BASH_SOURCE[0]}")/matrix.py" "$@"
