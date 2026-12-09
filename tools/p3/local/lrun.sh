#!/bin/bash
# lrun.sh [-t SECS] [-n TAG] [--x64] [--save] [--save-in TAR] [--save-out] [--gdb FILE] [--bin EXE] [--repo DIR] [-e VAR=VAL]...
# One command: run the p3pc.exe that lbuild.sh built for your worktree (32-bit by default) on the local machine, HIDDEN and SILENT, at below-normal priority, at most two
# game instances at once across all users (you WAIT for a slot), and collect the screenshots, log and output. The local counterpart of rrun.sh.
#   -t SECS     wall-clock limit (default 90, at most 3600; the game is stopped then, SOFT first (a close request, 10 s to leave cleanly, then forced): exit code 137 is the normal end of a timed run)
#   -n TAG      name of the run (default: a timestamp); files land in <shots>/local-<TAG>*
#   --x64       run the 64-bit build (lbuild.sh --x64)
#   --save      share one memory-card folder between your runs (default: a new empty one per run)
#   --save-in T start from the memory card in the tar T (a --save-out file: `./mc0/BASLUS-21621Save0/...`): a fixture; the run gets its own copy, T is never written
#   --save-out  keep the run's memory card (tar) as $ORPHEUS_SAVES/<TAG>.save.tar (default <saves>)
#   --gdb FILE  (x64 only: MSYS2's gdb cannot debug a 32-bit exe) run under gdb -batch with the commands of FILE (`run` first); its output is run.out
#   --bin EXE   another p3pc.exe (its DLLs must sit beside it)
#   --repo DIR  the checkout the build belongs to (default: $ORPHEUS_REPO, else the git checkout of the current directory, else the main checkout)
#   -e VAR=VAL  an environment variable for the game (any exported P4PC_* variable of the caller is forwarded as well)
# Always set, whatever you pass: P4PC_HIDDEN_WINDOW=1 (the window is created hidden and never shown; GL, captures and the scripted pad still work) and SDL's
# dummy audio driver (SDL_AUDIODRIVER / SDL_AUDIO_DRIVER = dummy: nothing is played; P4PC_AUDIO_DUMP=<file.wav> still records what the mixer renders). There is no flag to
# lift either. Also set (the caller's values of the first five are ignored): P4PC_ISO (the disc), P4PC_LOG_FILE, P4PC_SAVE_DIR, P4PC_CAPTURE_PNG (a shot_%d.png in the run
# directory), P4PC_DIAG=1, and defaults for P4PC_TRAP_CONTINUE=1 and P4PC_CONFIG=none (no settings file: the defaults, whatever is in the owner's %APPDATA%).
# Also set by default: P4PC_GLFINISH=1 (a glFinish before every swap: no GPU backlog, so a process that does die forced leaks no kernel pool; Windows dxgkrnl DxPd leak, docs/p3/LOCAL-RUN.md).
# `-e P4PC_GLFINISH=0` (or exporting it as 0) turns it off for a binary that bounds its own frames in flight (the p4gl fence ring); it also disables the render thread.
# P4PC_AUDIO_DUMP: `-e P4PC_AUDIO_DUMP=dump.wav` or /orpheus/run/<TAG>/dump.wav (the rrun.sh spelling) go to the run directory; the file is moved to local-<TAG>.dump.wav.
# Fetched into <shots>/: local-<TAG>_<frame>.png, local-<TAG>.out (stdout+stderr), local-<TAG>.env, local-<TAG>.log (the game's p4pc.log),
# local-<TAG>.crash.log (only after a crash), local-<TAG>.<name> for any other file the run wrote (a WAV is moved, not copied).
# Example:  P4PC_AUTOPRESS_FRAMES=1 P4PC_AUTOPRESS="cross@1540:3" P4PC_CAPTURE_FRAMES=1500,1800 lrun.sh -t 120 -n title
# Env: ORPHEUS_REPO, ORPHEUS_LOCAL (<local>), ORPHEUS_SHOTS (<shots>), ORPHEUS_SAVES (<saves>). Details: docs/p3/LOCAL-RUN.md.
set -uo pipefail
LIB_NAME=lrun.sh
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$HERE/llib.sh"

SHOTS=${ORPHEUS_SHOTS:-$ORPHEUS_WORK/orpheus-shots}
SAVES=${ORPHEUS_SAVES:-$ORPHEUS_WORK/orpheus-saves}
ISO=${ORPHEUS_ISO:-D:\\Shin Megami Tensei - Persona 3 FES (USA)\\Shin Megami Tensei - Persona 3 FES (USA).iso}
GDB=C:/msys64/mingw64/bin/gdb.exe
SECS=90; TAG=$(date +%Y%m%d-%H%M%S); SAVE=fresh; SAVEIN=; SAVEOUT=0; GDBF=; BIN=; REPO_ARG=; X64=0; XENV=()
while [ $# -gt 0 ]; do
  case $1 in
    -t) SECS=$2; shift ;;
    -n) TAG=$2; shift ;;
    --x64) X64=1 ;;
    --save) SAVE=shared ;;
    --save-in) SAVEIN=$2; shift ;;
    --save-out) SAVEOUT=1 ;;
    --gdb) GDBF=$2; shift ;;
    --bin) BIN=$2; shift ;;
    --repo) REPO_ARG=$2; shift ;;
    -e) XENV+=("$2"); shift ;;
    --wayland|--software|--visible|--show) llib_die "$1: there is no way to show a window or play sound from lrun.sh (hidden and silent are always on)" ;;
    -h|--help) sed -n 2,28p "$0"; exit 0 ;;
    *) llib_die "unknown argument $1" ;;
  esac
  shift
done
case $TAG in *[!A-Za-z0-9._-]*|""|[._-]*) llib_die "the tag must be letters, digits, . _ - and start with a letter or digit" ;; esac
case $SECS in ''|*[!0-9]*|0) llib_die "-t wants a number of seconds" ;; esac
if [ "$SECS" -gt 3600 ]; then echo "lrun.sh: -t is capped at 3600 s (a slot is shared)"; SECS=3600; fi

llib_repo "$REPO_ARG"
ARCH=win32; [ $X64 = 1 ] && ARCH=win64
if [ -z "$BIN" ]; then
  D=$LROOT/out/$KEY/$ARCH
  [ -f "$D/p3pc.latest" ] || llib_die "no $ARCH build for $KEY (run lbuild.sh$([ $X64 = 1 ] && echo ' --x64') from your worktree first)"
  BIN=$D/$(cat "$D/p3pc.latest")
fi
[ -f "$BIN" ] || llib_die "no binary at $BIN"
BIN=$(cd "$(dirname "$BIN")" && { pwd -W 2>/dev/null || pwd; })/$(basename "$BIN")
if [ -n "$GDBF" ]; then
  [ $X64 = 1 ] || llib_die "--gdb needs --x64 (MSYS2's gdb cannot debug a 32-bit exe)"
  [ -f "$GDBF" ] || llib_die "no gdb script $GDBF"
  [ -x "$GDB" ] || llib_die "no gdb at $GDB"
fi
[ -z "$SAVEIN" ] || [ -f "$SAVEIN" ] || llib_die "no save fixture $SAVEIN"

llib_lower_priority
RUNROOT=$LROOT/run/$KEY
R=$RUNROOT/$TAG
mkdir -p "$RUNROOT"
RW=$(cd "$RUNROOT" && { pwd -W 2>/dev/null || pwd; })/$TAG
rm -rf "$R"; mkdir -p "$R"
if [ $SAVE = shared ]; then SAVEDIR=$LROOT/save/$KEY; else SAVEDIR=$R/save; fi
mkdir -p "$SAVEDIR"
# (--force-local: tar would read `C:` as a host name)
if [ -n "$SAVEIN" ]; then tar --force-local -x -C "$SAVEDIR" -f "$SAVEIN"; fi
SAVEDIRW=$(cd "$SAVEDIR" && { pwd -W 2>/dev/null || pwd; })

# ---- the game's environment: the caller's P4PC_* (and -e), then ours: nothing below can be overridden
CALLER=$R/env.caller
{
  env | awk -F= '/^P4PC_/ && $1 != "P4PC_ISO" && $1 != "P4PC_LOG_FILE" && $1 != "P4PC_SAVE_DIR" && $1 != "P4PC_CAPTURE_PNG" && $1 != "P4PC_ELF" && $1 != "P4PC_DIAG" && $1 != "P4PC_HIDDEN_WINDOW" { print }'
  for kv in ${XENV[@]+"${XENV[@]}"}; do
    case ${kv%%=*} in
      P4PC_HIDDEN_WINDOW|SDL_AUDIODRIVER|SDL_AUDIO_DRIVER|SDL_VIDEODRIVER|P4PC_ISO|P4PC_LOG_FILE|P4PC_SAVE_DIR|P4PC_CAPTURE_PNG) echo "lrun.sh: -e ${kv%%=*} is fixed by lrun.sh, ignored" >&2 ;;
      *) echo "$kv" ;;
    esac
  done
} > "$CALLER"
while IFS= read -r line; do case $line in *=*) export "${line?}" ;; esac; done < "$CALLER"
export P4PC_TRAP_CONTINUE=${P4PC_TRAP_CONTINUE:-1} P4PC_CONFIG=${P4PC_CONFIG:-none}
# a glFinish per frame unless the caller says otherwise (unset or empty -> 1, 0 -> not set for the game): a deep GPU queue at the end of the process is what leaks kernel pool
case ${P4PC_GLFINISH-unset} in unset|"") export P4PC_GLFINISH=1 ;; 0) unset P4PC_GLFINISH ;; esac
export P4PC_ISO="$ISO" P4PC_LOG_FILE="$RW/p4pc.log" P4PC_SAVE_DIR="$SAVEDIRW" P4PC_CAPTURE_PNG="$RW/shot_%d.png" P4PC_DIAG=1
# P4PC_INPUT_SCRIPT=<route file> (state-keyed input, docs/p3/INPUT-SCRIPTS.md): its `include` lines are flattened into one file of the run directory
if [ -n "${P4PC_INPUT_SCRIPT:-}" ] && [ -f "$P4PC_INPUT_SCRIPT" ]; then
  FLATTEN=; for d in "$(dirname "$P4PC_INPUT_SCRIPT")" "$(dirname "$P4PC_INPUT_SCRIPT")/.." "$REPO/tools/p3/routes"; do [ -f "$d/flatten.py" ] && { FLATTEN=$d/flatten.py; break; }; done
  python "$FLATTEN" "$P4PC_INPUT_SCRIPT" "$R/input.script" || llib_die "cannot flatten $P4PC_INPUT_SCRIPT"
  export P4PC_INPUT_SCRIPT="$RW/input.script"
fi
if [ -n "${P4PC_AUDIO_DUMP:-}" ]; then   # the rrun.sh spellings: a bare name or /orpheus/run/<tag>/name is a file of the run directory
  case $P4PC_AUDIO_DUMP in /orpheus/run/*/*) P4PC_AUDIO_DUMP=$RW/${P4PC_AUDIO_DUMP##*/} ;; */*|?:*) ;; *) P4PC_AUDIO_DUMP=$RW/$P4PC_AUDIO_DUMP ;; esac
  export P4PC_AUDIO_DUMP
fi
export P4PC_HIDDEN_WINDOW=1 SDL_AUDIODRIVER=dummy SDL_AUDIO_DRIVER=dummy     # the owner's rule: no window, no sound; set last, so nothing above can change it
unset SDL_VIDEODRIVER P3W_VISIBLE
ENVF=$R/env
env | awk -F= '/^P4PC_|^SDL_AUDIO/ { print }' > "$ENVF"
rm -f "$CALLER"

# ---- a slot: at most ONE game instance (was two) at once across all users (you wait)
T0=$(llib_now)
llib_wait_slot "a game slot" "$LOCKS/run" 1 "$TAG $ARCH"   # owner/Izanagi 12/6: ONE local game run at a time
SLOT=$SLOT_DIR
T1=$(llib_now)
CHILD=; BACKUP=
cleanup() {
  if [ -n "$CHILD" ]; then llib_soft_stop "$CHILD" 10; fi
  if [ -n "${BACKUP:-}" ]; then taskkill //F //T //PID "$(llib_winpid "$BACKUP")" >/dev/null 2>&1; fi
  if [ -n "$SLOT" ]; then llib_lock_release "$SLOT"; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

echo "lrun.sh: $KEY ($ARCH) $(basename "$BIN"), tag $TAG, ${SECS}s limit, hidden window, dummy audio, below-normal priority, slot ${SLOT##*.}"
cd "$R"
# The game runs as our child; a watchdog loop here stops it at the limit (a close request first, 10 s to exit by itself, then taskkill /F of its tree: llib_soft_stop),
# and a detached backup does the same if this shell is killed.
if [ -n "$GDBF" ]; then
  cp "$GDBF" "$R/gdb.cmd"
  "$GDB" -batch -ex 'set pagination off' -x "$R/gdb.cmd" "$BIN" > "$R/run.out" 2>&1 &
else
  "$BIN" > "$R/run.out" 2>&1 &
fi
CHILD=$!
GW=$(llib_winpid "$CHILD")
llib_lock_add_pid "$SLOT" "$GW"   # the slot stays taken while the game lives, even if this shell is killed
DEADLINE=$(( $(date +%s) + SECS ))
( sleep $((SECS + 3)); llib_post_close "$GW" "p3pc*"; sleep 12; taskkill //F //T //FI "PID eq $GW" //FI "IMAGENAME eq p3pc*" >/dev/null 2>&1 ) >/dev/null 2>&1 &
BACKUP=$!
KILLED=0; SOFT=
while kill -0 "$CHILD" 2>/dev/null; do
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then
    TS=$(date +%s)
    if llib_soft_stop "$CHILD" 10; then SOFT="soft stop: left by itself after $(( $(date +%s) - TS )) s"; else SOFT="soft stop failed after $(( $(date +%s) - TS )) s: forced"; fi
    KILLED=1; break
  fi
  sleep 0.5
done
wait "$CHILD" 2>/dev/null; RC=$?
[ $KILLED = 1 ] && { echo "lrun.sh: time limit reached; $SOFT (exit code $RC)"; RC=137; }
taskkill //F //T //PID "$(llib_winpid "$BACKUP")" >/dev/null 2>&1; BACKUP=
CHILD=
T2=$(llib_now)
llib_lock_release "$SLOT"; SLOT=
echo "lrun.sh: p3pc exit code $RC (137 = killed at the time limit)"

# ---- collect (the same names as rrun.sh, local- instead of remote-)
mkdir -p "$SHOTS"
rm -f "$SHOTS/local-${TAG}"_*.png "$SHOTS/local-$TAG".* 2>/dev/null
N=0
for f in "$R"/shot_*.png; do
  [ -e "$f" ] || continue
  b=$(basename "$f" .png); cp "$f" "$SHOTS/local-${TAG}_${b#shot_}.png"; N=$((N+1))
done
for f in "$R"/*; do
  [ -f "$f" ] || continue
  case $(basename "$f") in
    env|run.out|p4pc.log|p4pc-crash.log|gdb.cmd|shot_*.png) ;;
    *) mv -f "$f" "$SHOTS/local-$TAG.$(basename "$f")" ;;
  esac
done
[ -f "$R/p4pc.log" ] && cp "$R/p4pc.log" "$SHOTS/local-$TAG.log"
[ -f "$R/run.out" ] && cp "$R/run.out" "$SHOTS/local-$TAG.out"
[ -s "$R/p4pc-crash.log" ] && cp "$R/p4pc-crash.log" "$SHOTS/local-$TAG.crash.log"
cp "$ENVF" "$SHOTS/local-$TAG.env"
if [ $SAVEOUT = 1 ]; then
  mkdir -p "$SAVES"
  tar --force-local -cf "$SAVES/$TAG.save.tar" -C "$SAVEDIR" . 2>/dev/null || true
  echo "lrun.sh: memory card of the run -> $SAVES/$TAG.save.tar ($(wc -c < "$SAVES/$TAG.save.tar") bytes)"
fi
echo "lrun.sh: $N screenshot(s), log and output in $SHOTS/local-$TAG*"
for f in "$SHOTS/local-$TAG.log" "$SHOTS/local-$TAG.out"; do
  [ -f "$f" ] && awk '/^p4gl: (OpenGL|[^ ]* *[0-9.]+ .*renderer)/ { print "  " substr($0, 1, 220) } /^p4diag: perf/ { last[++n] = $0 } END { for (i = (n > 3 ? n - 2 : 1); i <= n; i++) print "  " substr(last[i], 1, 220) }' "$f"
done
[ -s "$SHOTS/local-$TAG.crash.log" ] && echo "lrun.sh: the game left a crash log: $SHOTS/local-$TAG.crash.log"
for w in "$SHOTS/local-$TAG".*.wav "$SHOTS/local-$TAG".wav; do
  [ -f "$w" ] && echo "lrun.sh: audio dump $w ($(( $(stat -c %s "$w") / 1048576 )) MB): the disk is shared, delete it after the comparison (keep at most one baseline WAV per route, note its frame count and sha256)"
done
echo "lrun.sh: waited $(llib_el "$T0" "$T1")s for a slot, ran $(llib_el "$T1" "$T2")s"
# keep the 12 newest run directories of this key
ls -dt "$RUNROOT"/*/ 2>/dev/null | tail -n +13 | xargs -r rm -rf 2>/dev/null || true
exit $RC
