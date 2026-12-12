#!/bin/bash
# nightly.sh: the nightly run of the story set (tools/p3/matrix.py --set story: every route of tools/p3/routes/README.md that ends by itself, on Linux i386, win32, win64 and Linux x86-64) on origin/main,
# against the last night that passed as the control. A route that regressed is the headline.
#
#   tools/p3/nightly.sh [--no-update] [--set SET]
#
# Where it runs: on the local machine (Git Bash), driving the remote tools (rbuild.sh / rrun.sh: the same hosts, locks, slots and busy gates as every other user), so nothing new runs on the hosts:
# no cron job, no daemon, no checkout there (a build home ~/orpheus-matrix, 1-3 GB, which --clean-homes removes, and runs in ~/orpheus/run/<tag> that are deleted when they end).
# The PC only needs to be on and to have the ssh keys (`ssh -o BatchMode=yes $ORPHEUS_BUILD_HOST true`). To schedule it: a daily Windows Task Scheduler task whose action is the program
# `C:\Program Files\Git\bin\bash.exe` with the arguments `-lc <nightly-tree>/tools/p3/nightly.sh` (docs/p3/REMOTE.md "Proof matrix", "Nightly"), in a dedicated checkout
# (`git worktree add --detach <nightly-tree> origin/main`, which this script moves to origin/main before it runs, so that the tools are main's; --no-update leaves it alone).
# NOT installed by anything in the repository: scheduling it is the maintainer's choice.
#
# Output: <evidence>/<date>/ (matrix.py's evidence directory: summary.txt with the verdict first, matrix.md / .tsv / .json, runs/, compare/), one line per night appended to
# <evidence>/nightly.log (`<date> <time> PASS|FAIL|INCOMPLETE <commit> control <commit> ...`, `REGRESSION: <routes>` when a route that passed on the control fails),
# latest.txt (the newest summary.txt), last-pass (the commit of the newest PASS: tomorrow's control). The control's runs come from the cache (the game is deterministic: the run of the same
# binary, route and fixture is the same), so a night costs the commit's own runs: about 90 runs, most of them under a minute of game time.
# The state lines are compared with --mask-readouts: the input script's battle-menu readout (`menu= wheel= skill= item= pers=`) reads a battle panel's work area whether or not it exists, so it differs between two
# binaries of a different layout although the game does not (`fn430` and `f1old` raw against a control binary: 242 and 168 lines, only those fields; docs/p3/bug-classes.md class 26 "Status").
# Environment: NIGHTLY_ROOT (the evidence directory), NIGHTLY_JOBS (runs at once, default 3), NIGHTLY_WAIT (seconds a build or run waits for a free host, default 4 h).
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
ROOT=${NIGHTLY_ROOT:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-evidence/nightly}
SET=story; UPDATE=1
while [ $# -gt 0 ]; do
  case $1 in
    --no-update) UPDATE=0 ;;
    --set) SET=$2; shift ;;
    -h|--help) sed -n 2,19p "$0"; exit 0 ;;
    *) echo "nightly.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
mkdir -p "$ROOT"
cd "$REPO" || exit 2
LOG=$ROOT/nightly.log
timeout 300 git fetch -q origin main || echo "nightly: git fetch origin main failed: using origin/main as it was" >&2
# a dedicated, detached checkout follows origin/main (the tools and the route manifest are main's); a branch checkout is left as it is
if [ $UPDATE = 1 ] && [ -z "$(git symbolic-ref -q HEAD)" ] && [ -z "$(git status --porcelain --untracked-files=no)" ]; then
  git checkout -q --detach origin/main && git submodule update --init -q decomp
fi
SHA=$(git rev-parse --verify origin/main^{commit}) || { echo "$(date '+%Y-%m-%d %H:%M') INCOMPLETE nightly: no origin/main" >> "$LOG"; exit 2; }
CTL=none
if [ -f "$ROOT/last-pass" ]; then
  P=$(cat "$ROOT/last-pass"); git cat-file -e "$P^{commit}" 2> /dev/null && CTL=$P
fi
D=$(date +%Y-%m-%d); EV=$ROOT/$D
[ -e "$EV" ] && EV=$ROOT/$D-$(date +%H%M)
echo "nightly: $(date '+%F %T') origin/main ${SHA:0:7}, control ${CTL:0:7}, set $SET -> $EV"
mkdir -p "$ROOT/tmp"
python "$HERE/matrix.py" --commit "$SHA" --control "$CTL" --set "$SET" --mask-readouts --out "$EV" --jobs "${NIGHTLY_JOBS:-3}" --build-wait "${NIGHTLY_WAIT:-14400}" --run-wait "${NIGHTLY_WAIT:-14400}" > "$ROOT/tmp/stdout.txt" 2> "$ROOT/tmp/stderr.txt"
RC=$?
mkdir -p "$EV"
mv -f "$ROOT/tmp/stdout.txt" "$EV/stdout.txt"; mv -f "$ROOT/tmp/stderr.txt" "$EV/stderr.txt"
if [ -f "$EV/summary-line.txt" ]; then LINE=$(cat "$EV/summary-line.txt"); else LINE="$(date '+%Y-%m-%d %H:%M') INCOMPLETE ${SHA:0:7} control ${CTL:0:7} set=$SET matrix.py rc=$RC and no summary (see $EV/stderr.txt)"; fi
echo "$LINE" >> "$LOG"
[ -f "$EV/summary.txt" ] && cp -f "$EV/summary.txt" "$ROOT/latest.txt"
[ $RC = 0 ] && echo "$SHA" > "$ROOT/last-pass"
echo "$LINE"
exit $RC
