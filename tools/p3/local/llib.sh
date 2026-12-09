#!/bin/bash
# Shared by lbuild.sh and lrun.sh (sourced): the repository and its key, the process priority, the locks. See docs/p3/LOCAL-RUN.md.
#
# Rules this file enforces for every local build and run on the Windows PC, whoever calls it (the owner's rules):
#   - below-normal priority: the script lowers its own priority class first, so ninja, clang, python and the game inherit it;
#   - one build at a time (lock directory), ninja -j2; at most two game instances at once across all users (two slot directories);
#     a caller that finds the lock or the slots taken WAITS (prints who has it), it does not fail;
#   - no window, no sound: lrun.sh sets P4PC_HIDDEN_WINDOW=1 and SDL's dummy audio driver after everything else; nothing can override them.

ORPHEUS_WORK=${ORPHEUS_WORK:-$HOME/orpheus-work}   # the local work area (docs/p3/LOCAL-RUN.md "Configuration")
LROOT=${ORPHEUS_LOCAL:-$ORPHEUS_WORK/local}
LOCKS=$LROOT/locks

# the close-request helper (tools/p3/win/softstop.py): beside the tree this file is deployed from, or the deployed copy of lrun's directory
if [ -z "${LIB_SOFTSTOP:-}" ]; then
  for LIB_SOFTSTOP in "$(dirname "${BASH_SOURCE[0]}")/../win/softstop.py" "$(dirname "${BASH_SOURCE[0]}")/softstop.py" "$LROOT/softstop.py"; do [ -f "$LIB_SOFTSTOP" ] && break; done
fi
LIB_PY=${P4_PYTHON:-python}
[ -f "$LIB_PY" ] || LIB_PY=python

llib_die() { echo "$LIB_NAME: $*" >&2; exit 2; }
llib_now() { date +%s.%N; }
llib_el() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f", b - a }'; }

# The Windows pid of this shell (what tasklist and PowerShell know).
llib_winpid() { cat "/proc/${1:-$$}/winpid" 2>/dev/null || echo "$$"; }

# ---------------------------------------------------------------- stopping a GPU process (docs/p3/LOCAL-RUN.md "Stopping a game", bug class platform/dxgkrnl-pool-leak)
# A process that dies (taskkill /F, TerminateProcess, timeout -s KILL, os._exit) with a GL context alive and GPU work queued leaks ~8 KB of the kernel's non-paged
# pool (dxgkrnl tag DxPd) per pending submission until the next reboot. So a game is never forced first: llib_soft_stop asks it to close like a user does
# (WM_CLOSE posted to the process's top-level windows, hidden ones included, by tools/p3/win/softstop.py --post: `taskkill` without /F reported success and did
# nothing for the port's hidden window; the port turns the message into SDL_EVENT_WINDOW_CLOSE_REQUESTED -> exit(0) -> glFinish + context destroy, p4gl_context.c),
# waits, and only then forces it.

# llib_soft_stop MSYSPID [SECONDS=10]: 0 when the process left by itself, 1 when it had to be forced. MSYSPID is the `$!` of a child of this shell.
# A process with no window to close (gdb, a console tool) is forced at once: waiting would only delay. LLIB_FORCE_STOP=1 skips the close request (a MEASUREMENT switch:
# how much kernel pool a forced end leaks, tools/p3/local/poolrun.sh; never for real runs).
llib_soft_stop() {
  local pid=$1 wait=${2:-10} w i
  kill -0 "$pid" 2>/dev/null || return 0
  w=$(llib_winpid "$pid")
  if [ "${LLIB_FORCE_STOP:-0}" != 1 ] && "$LIB_PY" "$LIB_SOFTSTOP" --post "$w" >/dev/null 2>&1; then
    for ((i = 0; i < wait * 4; i++)); do
      kill -0 "$pid" 2>/dev/null || return 0
      sleep 0.25
    done
    echo "${LIB_NAME:-llib}: pid $w ignored the close request for ${wait} s: forcing it (its queued GPU work may leak kernel pool)" >&2
  else
    echo "${LIB_NAME:-llib}: pid $w has no window to close (or LLIB_FORCE_STOP=1): forcing it" >&2
  fi
  taskkill //F //T //PID "$w" >/dev/null 2>&1
  return 1
}

# llib_post_close WINPID IMAGEGLOB: the close request to a Windows pid (not a child of this shell: a detached backup), but only while that pid still is a process of that image
# name (tasklist): a pid that was reused by something else is not touched.
llib_post_close() {
  local out
  out=$(tasklist //FI "PID eq $1" //FI "IMAGENAME eq $2" //NH 2>/dev/null)
  case $out in *" $1 "*) "$LIB_PY" "$LIB_SOFTSTOP" --post "$1" >/dev/null 2>&1 ;; esac
}

# llib_run_limited SECS CMD [ARGS...]: `timeout -s KILL SECS CMD` with a soft stop first. The caller's redirections apply to CMD. Returns CMD's status, or 137 when the
# limit was reached (what timeout -s KILL gave, however the process then ended). A shell that is killed while this runs leaves CMD to the caller's own trap.
llib_run_limited() {
  local secs=$1 child deadline
  shift
  "$@" &
  child=$!
  deadline=$(( $(date +%s) + secs ))
  while kill -0 "$child" 2>/dev/null; do
    if [ "$(date +%s)" -ge "$deadline" ]; then
      llib_soft_stop "$child" 10
      wait "$child" 2>/dev/null
      return 137
    fi
    sleep 0.5
  done
  wait "$child"
}

# Lowers the priority class of this shell to BelowNormal; every process it starts inherits the class.
llib_lower_priority() {
  local w; w=$(llib_winpid)
  powershell.exe -NoProfile -NonInteractive -Command "(Get-Process -Id $w).PriorityClass = 'BelowNormal'" >/dev/null 2>&1 \
    || echo "$LIB_NAME: warning: could not lower the priority class of pid $w" >&2
}

# ---------------------------------------------------------------- the repository and its key
# REPO: --repo, $ORPHEUS_REPO, the git checkout of the current directory, else the main checkout. KEY: <name>-<6 hex of the path>: one build directory per worktree.
llib_repo() {
  local r=${1:-${ORPHEUS_REPO:-}}
  if [ -z "$r" ]; then r=$(git rev-parse --show-toplevel 2>/dev/null || true); fi
  if [ -z "$r" ] || [ ! -f "$r/CMakeLists.txt" ] || [ ! -d "$r/tools/p3" ]; then
    echo "$LIB_NAME: not in an Orpheus checkout (and no --repo / ORPHEUS_REPO)" >&2; exit 2
  fi
  REPO=$(cd "$r" && { pwd -W 2>/dev/null || pwd; })
  local name h
  name=$(basename "$REPO" | tr -c 'A-Za-z0-9._\n-' '_')
  h=$(printf '%s' "${REPO,,}" | sha1sum | cut -c1-6)
  KEY=$name-$h
}

# ---------------------------------------------------------------- locks
# A lock is a directory made by mkdir (atomic) holding an `owner` file. A lock whose owner processes are all gone is taken over.
llib_pid_alive() {   # a windows pid
  local out
  [ -n "$1" ] || return 1
  out=$(tasklist //FI "PID eq $1" //NH 2>/dev/null || true)
  case $out in *" $1 "*) return 0 ;; esac
  return 1
}

llib_lock_stale() {  # dir
  local d=$1 f=$1/owner pids p age
  if [ ! -f "$f" ]; then   # just made, the owner file is not written yet: stale only when old
    age=$(( $(date +%s) - $(stat -c %Y "$d" 2>/dev/null || date +%s) ))
    [ "$age" -gt 30 ]; return
  fi
  pids=$(sed -n 's/^winpids=//p' "$f")
  for p in $pids; do llib_pid_alive "$p" && return 1; done
  return 0
}

llib_lock_try() {    # dir info : 0 when taken
  local d=$1 info=$2
  mkdir -p "$(dirname "$d")"
  if mkdir "$d" 2>/dev/null; then
    printf 'winpids=%s\nkey=%s\ninfo=%s\nsince=%s\n' "$(llib_winpid)" "${KEY:-?}" "$info" "$(date +%s)" > "$d/owner"
    return 0
  fi
  if llib_lock_stale "$d" && mkdir "$d.brk" 2>/dev/null; then   # take a stale lock over (the .brk directory serialises the takers)
    if llib_lock_stale "$d"; then rm -rf "$d"; fi
    rmdir "$d.brk" 2>/dev/null
  fi
  return 1
}

llib_lock_add_pid() { # dir winpid : the lock stays held while this pid lives (the game, when the shell is killed)
  [ -f "$1/owner" ] && sed -i "s/^winpids=.*/&  $2/" "$1/owner"
}

llib_lock_release() { rm -rf "$1" 2>/dev/null; }

llib_lock_holder() { # dir : a line about the holder
  local f=$1/owner
  [ -f "$f" ] || { echo "(starting)"; return; }
  echo "$(sed -n 's/^key=//p' "$f") $(sed -n 's/^info=//p' "$f") (for $(( $(date +%s) - $(sed -n 's/^since=//p' "$f") ))s)"
}

# llib_wait_lock WHAT dir info : waits (never fails) until the lock is taken
llib_wait_lock() {
  local what=$1 d=$2 info=$3 n=0
  until llib_lock_try "$d" "$info"; do
    if [ $((n % 15)) = 0 ]; then echo "$LIB_NAME: waiting for $what: held by $(llib_lock_holder "$d")"; fi
    n=$((n + 1)); sleep 2
  done
}

# llib_wait_slot WHAT BASENAME N info : waits for one of N slot directories BASENAME.1..N; sets SLOT_DIR
llib_wait_slot() {
  local what=$1 base=$2 max=$3 info=$4 n=0 i held
  while :; do
    for i in $(seq 1 "$max"); do
      if llib_lock_try "$base.$i" "$info"; then SLOT_DIR=$base.$i; return 0; fi
    done
    if [ $((n % 15)) = 0 ]; then
      held=; for i in $(seq 1 "$max"); do held="$held [$(llib_lock_holder "$base.$i")]"; done
      echo "$LIB_NAME: waiting for $what ($max at a time):$held"
    fi
    n=$((n + 1)); sleep 2
  done
}
