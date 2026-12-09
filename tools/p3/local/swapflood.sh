#!/bin/bash
# swapflood.sh TAG SECS "mode:draws:size" ...   (env NOSWAP=1 LIMIT=40000)
# Several tools/p3/win/swapflood.py runs (a hidden WGL frame loop with a chosen bound on the GPU queue, and the kernel's live Via5 count beside it) in ONE hold of the single
# game slot (it waits for the slot like lrun.sh, below-normal priority). Output: <shots>/swapflood-TAG.txt. docs/p3/LOCAL-RUN.md "Via5 is system-wide".
#   swapflood.sh t1 12 none:0:64 ring2:0:64 finish:0:64          swaps at ~2,700 fps: no backlog in any mode
#   NOSWAP=1 swapflood.sh t2 10 none:10:4096 ring2:10:4096        no swap, GPU-bound: `none` queues one Via5 packet per flushed frame (aborts at LIMIT), the ring bounds it
TAG=$1; SECS=$2; shift 2
LIB_NAME=swapflood.sh
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$HERE/llib.sh"
llib_lower_priority
llib_wait_slot "a game slot" "$LOCKS/run" 1 "swapflood $TAG"
SLOT=$SLOT_DIR
trap 'llib_lock_release "$SLOT"' EXIT
SHOTS=${ORPHEUS_SHOTS:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-shots}
mkdir -p "$SHOTS"
OUT=$SHOTS/swapflood-$TAG.txt
: > "$OUT"
PYSCRIPT=$(cd "$HERE/../win" && pwd -W 2>/dev/null || pwd)/swapflood.py
for spec in "$@"; do
  IFS=: read mode draws size <<< "$spec"
  echo "=== $spec $(date +%H:%M:%S)" >> "$OUT"
  "$LIB_PY" "$PYSCRIPT" "$mode" "$SECS" "${draws:-0}" "${size:-64}" >> "$OUT" 2>&1 &
  PID=$!
  llib_lock_add_pid "$SLOT" "$(llib_winpid $PID)"
  wait $PID
  sleep 4
done
cat "$OUT"
