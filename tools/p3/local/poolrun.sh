#!/bin/bash
# poolrun.sh TAG [lrun.sh arguments...]
# One lrun.sh run with the kernel-pool counter around it (tools/p3/win/poolcount.py, read-only): how many dxgkrnl DxPd entries (one per GPU submission that
# has not retired) the process left behind when it ended (docs/p3/LOCAL-RUN.md "The Windows GPU kernel leak").
#   floor before   the lowest leaked floor (DxPd - Via5, see poolcount.py) of 24 samples before the run: a running GPU process holds equally many DxPd and Via5 entries,
#                  so its backlog does not move the floor, nor do the bursts of other GPU programs of the PC (tens of thousands of entries every few seconds)
#   floor after    the same 12-sample minimum 15 s after lrun.sh returned; the difference to `floor before` is what the run leaked (about 8 KB of non-paged pool each,
#                  until the next reboot). Noise is about +-500 entries; a real leak is thousands.
#   Via5 live      the median and the maximum of the live scheduler packets during the run: the median is the idle level (a few thousand), the maximum the deepest backlog
#                  of the game plus any burst of another GPU program
#   Via5 IS SYSTEM-WIDE: every GPU process of the PC adds to it (another lane's K=4 test peaked at 560,841 while a 60 fps game was being measured). So the .pool file also names the
#                  other processes that had the NVIDIA GL/Vulkan driver loaded during the run (poolcount.py --foreign-watch) and quotes the game's OWN fence-ring line (frames at which
#                  the GPU still held the older frame: 0 = this process never queued more than the ring's depth, whatever Via5 says). Read a high Via5 only with those two lines.
# Output: <shots>/local-TAG.pool (the numbers) and local-TAG.pool.csv (every sample); lrun.sh's own files as usual. lrun.sh's exit code is returned.
# Example:  P4PC_TURBO=1 poolrun.sh pool1 -t 40 -n pool1 --bin <work>/batch-scratch/base/p3pc-01ae47348257.exe
TAG=$1; shift
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PY=${P4_PYTHON:-python}
COUNT=$HERE/../win/poolcount.py
SHOTS=${ORPHEUS_SHOTS:-$ORPHEUS_WORK/orpheus-shots}
mkdir -p "$SHOTS"
SECS=90
for ((i = 1; i <= $#; i++)); do [ "${!i}" = -t ] && { j=$((i + 1)); SECS=${!j}; }; done
before=$("$PY" "$COUNT" --floor --n 24 --json)
"$PY" "$COUNT" --watch $((SECS + 60)) --interval 0.25 --csv "$SHOTS/local-$TAG.pool.csv" > "$SHOTS/local-$TAG.pool.watch" 2>&1 &
WATCH=$!
"$PY" "$COUNT" --foreign-watch $((SECS + 60)) --interval 4 --exclude 'p3pc*' --out "$SHOTS/local-$TAG.pool.foreign" > /dev/null 2>&1 &
FWATCH=$!
bash "$HERE/lrun.sh" "$@"
RC=$?
sleep 15
after=$("$PY" "$COUNT" --floor --n 24 --json)
kill "$WATCH" "$FWATCH" 2>/dev/null; wait "$WATCH" "$FWATCH" 2>/dev/null
"$PY" "$HERE/../win/poolcount.py" --summary "$before" "$after" "$SHOTS/local-$TAG.pool.csv" "$TAG" "$RC" "$SHOTS/local-$TAG.pool.foreign" "$SHOTS/local-$TAG.out" > "$SHOTS/local-$TAG.pool"
cat "$SHOTS/local-$TAG.pool"
exit $RC
