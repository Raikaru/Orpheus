#!/bin/bash
# Run p3pc.exe from the build directory for a test, the way tools/p3/remote/rrun.sh does on the other hosts: its own run directory, its own memory card
# folder, a time limit, the log and the screenshots left in the run directory. A player starts p3pc.exe by double click instead (docs/p3/WINDOWS.md).
#
#   tools/p3/win/run.sh [-n TAG] [-t SECS] [--save-in CARD.tar] [--iso FILE] [--bin p3pc.exe]
#
# The run is hidden and silent (P4PC_HIDDEN_WINDOW=1, SDL_AUDIODRIVER=dummy): no window, no sound. tools/p3/win/check_hidden.py proves it for a build.
#
# Every P4PC_* variable of the caller reaches the game (P4PC_AUTOPRESS, P4PC_CAPTURE_FRAMES, P4PC_TURBO, P4PC_MC_NO_CARD ...). The disc image is
# P4PC_ISO, --iso, or the one the game remembers in %APPDATA%\Orpheus\Persona3FES\orpheus.ini. The run directory is $P3W_RUN/<tag> (default
# <repo>/../orpheus-win-run/<tag>); it holds run.out (the game's whole output), save/ (the card) and shot_<flip>.png (the captures).
set -u
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && { pwd -W 2>/dev/null || pwd; })
build=${P3W_BUILD:-$root/../orpheus-win-build}
runs=${P3W_RUN:-$root/../orpheus-win-run}
tag=run; secs=60; savein=; bin=$build/p3pc.exe
while [ $# -gt 0 ]; do
  case $1 in
    -n) tag=$2; shift 2 ;; -t) secs=$2; shift 2 ;; --save-in) savein=$2; shift 2 ;;
    --iso) export P4PC_ISO=$2; shift 2 ;; --bin) bin=$2; shift 2 ;;
    *) echo "run.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
r=$runs/$tag
rm -rf "$r"; mkdir -p "$r/save"
# (--force-local: tar would read `C:` as a host name)
[ -n "$savein" ] && tar --force-local -x -C "$r/save" -f "$savein"
# Silent and invisible by default (the owner's desktop): the window is created hidden and never shown (P4PC_HIDDEN_WINDOW=1: SDL_WINDOW_HIDDEN, a GL context and the
# captures still work), the audio goes to SDL's dummy driver (P4PC_AUDIO_DUMP=file still records what the mixer renders). P3W_VISIBLE=1 lifts both for a player-path check.
if [ "${P3W_VISIBLE:-0}" != 1 ]; then
  export P4PC_HIDDEN_WINDOW=1 SDL_AUDIODRIVER=dummy SDL_AUDIO_DRIVER=dummy
fi
export P4PC_SAVE_DIR=$r/save P4PC_LOG_FILE=$r/p4pc.log P4PC_CAPTURE_PNG=$r/shot_%d.png P4PC_TRAP_CONTINUE=${P4PC_TRAP_CONTINUE-1} P4PC_DIAG=1
# A GPU process must not die with queued work (the Windows dxgkrnl DxPd leak: ~8 KB of kernel pool per pending submission until the next reboot, docs/p3/LOCAL-RUN.md): a
# glFinish per frame (P4PC_GLFINISH=1, unless the caller sets it; 0 = off) keeps the queue empty, and the limit is a close request first, a forced end only after 10 s.
case ${P4PC_GLFINISH-unset} in unset|"") export P4PC_GLFINISH=1 ;; 0) unset P4PC_GLFINISH ;; esac
LIB_NAME=run.sh
. "$here/../local/llib.sh"
cd "$r"
llib_run_limited "$secs" "$bin" > "$r/run.out" 2>&1
echo "run.sh: exit code $? (137 = stopped at the ${secs}s limit, soft first); $r"
