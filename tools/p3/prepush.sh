#!/bin/bash
# prepush.sh: the pre-push guard of Orpheus: the smoke set of tools/p3/matrix.py (New Game -> 4/18 with the first battle, and the Tartarus visit: 2 routes) on the commit that is about
# to be pushed, built and run remotely for Linux i386, win32, win64 and Linux x86-64, against origin/main as the control. The first line of the output is the verdict:
#
#     PREPUSH PASS: ...       the routes end, 0 TRAP lines, Linux / win32 / win64 / Linux x86-64 identical (flips, state lines, audio), and the same as origin/main (or: CHANGED, listed)
#     PREPUSH FAIL: ...       something broke (a REGRESSION when origin/main passes it); the push is refused
#     PREPUSH INCOMPLETE: ... a build or a run did not happen (every host busy for 15 minutes, a build error): refused too (PREPUSH_ALLOW_INCOMPLETE=1 lets it through)
#
#   tools/p3/prepush.sh [--fast] [--force] [--strict] [--control REV] [REV]    test REV (default HEAD) now
#   tools/p3/prepush.sh --install [--fast]     make it a git pre-push hook of this repository (opt-in; shared by every worktree: .git/hooks/pre-push); --uninstall removes it
#   tools/p3/prepush.sh --hook [--fast] REMOTE URL    what the installed hook runs (git gives the refs on stdin): only a push to refs/heads/main is tested (PREPUSH_REFS=all: every branch)
#
#   --fast     Linux i386 only (about 3-6 minutes with a warm build home: one incremental build, two routes, ~1 minute of game time); without it four builds and 8 runs (Wine is 2-3 times slower)
#   --force    run even when the push changes nothing that is built or run (docs/, *.md, LICENSES/: that is a PASS without a run)
#   --strict   a route that differs from origin/main is a FAIL (default: PASS with the difference listed as CHANGED: a commit that changes the game moves its routes)
#   --control  another control than origin/main (default: origin/main as last fetched; a fetch is tried first)
# Environment: PREPUSH_SKIP=1 (or `git push --no-verify`) bypasses the hook; PREPUSH_FAST=1 / `git config orpheus.prepushFast true` = --fast; PREPUSH_WAIT=SECONDS (default 900) is how long a build or a run
# waits for a free host (another project's jobs can keep a shared host busy for hours) before the result is INCOMPLETE; PREPUSH_VERBOSE=1 shows matrix.py's progress; PREPUSH_ALLOW_INCOMPLETE=1.
# Evidence: <evidence>/prepush-<stamp>-<commit>/ (summary.txt = the output below). The hosts, the cache and the cleaning: docs/p3/REMOTE.md "Proof matrix".
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
cd "$REPO" || exit 2
FAST=0; FORCE=0; STRICT=0; CONTROL=""; MODE=run; REV=""
[ "${PREPUSH_FAST:-0}" = 1 ] && FAST=1
[ "$(git config --get orpheus.prepushFast 2>/dev/null)" = true ] && FAST=1
while [ $# -gt 0 ]; do
  case $1 in
    --fast) FAST=1 ;;
    --force) FORCE=1 ;;
    --strict) STRICT=1 ;;
    --control) CONTROL=$2; shift ;;
    --install) MODE=install ;;
    --uninstall) MODE=uninstall ;;
    --hook) MODE=hook; shift; break ;;
    -h|--help) sed -n 2,21p "$0"; exit 0 ;;
    -*) echo "prepush.sh: unknown argument $1" >&2; exit 2 ;;
    *) REV=$1 ;;
  esac
  shift
done

hook_file() { local d; d=$(git config --get core.hooksPath 2>/dev/null) || d=""; if [ -n "$d" ]; then echo "$d/pre-push"; else git rev-parse --git-path hooks/pre-push; fi; }
MARK="# orpheus-prepush-guard"

if [ $MODE = install ]; then
  f=$(hook_file)
  mkdir -p "$(dirname "$f")"
  if [ -f "$f" ] && ! head -3 "$f" | awk -v m="$MARK" '$0 == m { f = 1 } END { exit !f }'; then
    echo "prepush.sh: $f exists and is not this guard's; not touching it (move it away or call tools/p3/prepush.sh --hook from it)" >&2; exit 2
  fi
  {
    echo '#!/bin/sh'
    echo "$MARK"
    echo '# Installed by tools/p3/prepush.sh --install: the smoke set of tools/p3/matrix.py on the commit being pushed to main (remove: tools/p3/prepush.sh --uninstall).'
    echo '# Bypass for one push: git push --no-verify   or   PREPUSH_SKIP=1 git push'
    echo 'top=$(git rev-parse --show-toplevel) || exit 0'
    echo '[ -f "$top/tools/p3/prepush.sh" ] || exit 0'
    echo "exec bash \"\$top/tools/p3/prepush.sh\" --hook$([ $FAST = 1 ] && echo ' --fast') \"\$@\""
  } > "$f"
  chmod +x "$f"
  echo "prepush.sh: installed $f ($([ $FAST = 1 ] && echo 'Linux only' || echo 'Linux, win32, win64, Linux x86-64'); only pushes to refs/heads/main are tested; bypass: git push --no-verify)"
  exit 0
fi
if [ $MODE = uninstall ]; then
  f=$(hook_file)
  if [ -f "$f" ] && head -3 "$f" | awk -v m="$MARK" '$0 == m { f = 1 } END { exit !f }'; then rm -f "$f"; echo "prepush.sh: removed $f"; else echo "prepush.sh: no guard installed at $f"; fi
  exit 0
fi

if [ $MODE = hook ]; then
  [ "${PREPUSH_SKIP:-0}" = 1 ] && { echo "prepush: PREPUSH_SKIP=1: not tested" >&2; exit 0; }
  REV=""
  while read -r lref lsha rref rsha; do
    [ -z "${lsha:-}" ] && continue
    case $lsha in 0000000000000000000000000000000000000000) continue ;; esac   # a deletion
    if [ "$rref" = refs/heads/main ] || [ "${PREPUSH_REFS:-main}" = all ]; then REV=$lsha; break; fi
  done
  [ -z "$REV" ] && exit 0      # not a push to main: nothing to prove
fi
[ -z "$REV" ] && REV=HEAD
SHA=$(git rev-parse --verify "$REV^{commit}") || { echo "PREPUSH FAIL: $REV is not a commit"; exit 2; }
SHORT=${SHA:0:7}

if [ -z "$CONTROL" ]; then
  timeout 60 git fetch -q origin main 2>/dev/null || echo "prepush: git fetch origin main failed: the control is origin/main as it was" >&2
  CONTROL=$(git rev-parse --verify -q origin/main^{commit}) || CONTROL=none
fi
if [ "$CONTROL" = "$SHA" ]; then CONTROL=none; fi

# nothing that is built or run changed: a PASS without a run (the binaries of the control are the binaries of the push)
if [ $FORCE = 0 ] && [ "$CONTROL" != none ]; then
  CH=$(git diff --name-only "$CONTROL" "$SHA" -- 2>/dev/null | awk '!/^docs\// && !/\.md$/ && !/^LICENSES\// && !/^NOTICE$/ && !/^LICENSE$/ && !/^REUSE\.toml$/ { n++ } END { print n + 0 }')
  if [ "$CH" = 0 ]; then
    echo "PREPUSH PASS: $SHORT changes nothing that is built or run against ${CONTROL:0:7} (docs/, *.md, licence files only): not run (--force runs it anyway)"
    exit 0
  fi
fi

TS=$(date +%Y%m%d-%H%M%S)
EV=${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-evidence/matrix/prepush-$TS-$SHORT
ARGS=(--commit "$SHA" --set smoke --out "$EV" --build-wait "${PREPUSH_WAIT:-900}" --run-wait "${PREPUSH_WAIT:-900}")
[ "$CONTROL" = none ] && ARGS+=(--control none) || ARGS+=(--control "$CONTROL")
[ $FAST = 1 ] && ARGS+=(--targets lx)
[ $STRICT = 1 ] && ARGS+=(--strict)
echo "prepush: testing $SHORT ($(git log -1 --format=%s "$SHA" | cut -c1-70)) against ${CONTROL:0:7}, smoke set, $([ $FAST = 1 ] && echo 'Linux only' || echo 'Linux, win32, win64, Linux x86-64'); evidence $EV" >&2
OUT=$(mktemp)
if [ "${PREPUSH_VERBOSE:-0}" = 1 ]; then python "$HERE/matrix.py" "${ARGS[@]}" > "$OUT"; RC=$?
else python "$HERE/matrix.py" "${ARGS[@]}" > "$OUT" 2> /dev/null; RC=$?; fi
if [ ! -s "$OUT" ]; then
  echo "PREPUSH INCOMPLETE: matrix.py printed nothing (rc=$RC); see $EV/matrix.log"
  rm -f "$OUT"; [ "${PREPUSH_ALLOW_INCOMPLETE:-0}" = 1 ] && exit 0; exit 2
fi
sed '1s/^MATRIX /PREPUSH /' "$OUT"
rm -f "$OUT"
case $RC in
  0) exit 0 ;;
  2) [ "${PREPUSH_ALLOW_INCOMPLETE:-0}" = 1 ] && { echo "prepush: INCOMPLETE allowed by PREPUSH_ALLOW_INCOMPLETE=1" >&2; exit 0; }; exit 2 ;;
  *) exit 1 ;;
esac
