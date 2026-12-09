#!/bin/bash
# conc.sh TAG BINDIR SPEC...      SPEC = K:ring:turbo:rt:secs  (ring: 0..4 or - for the binary's default; turbo 0|1|2; rt 1|0)
# Runs tools/p3/win/conc.py (K concurrent hidden games under a watchdog) for each SPEC in turn, inside ONE hold of the single local game slot (it waits for the slot like lrun.sh,
# below-normal priority). BINDIR holds p3pc.exe and its DLLs (an lbuild.sh output directory copy). One result line per SPEC on stdout and in <shots>/conc-TAG-<n>.json.
# CONC_ENV="P4PC_RESOLUTION=scale:4 ..." adds game environment (GPU-bound load) for every SPEC.
# docs/p3/LOCAL-RUN.md "Concurrent games".   Example:  conc.sh c1 <work>/batch-scratch/new/w32 1:2:1:1:40 2:2:1:1:40 4:0:1:1:40
TAG=$1; BINDIR=$2; shift 2
LIB_NAME=conc.sh
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$HERE/llib.sh"
llib_lower_priority
llib_wait_slot "a game slot" "$LOCKS/run" 1 "conc $TAG"
SLOT=$SLOT_DIR
trap 'llib_lock_release "$SLOT"' EXIT
PYSCRIPT=$(cd "$HERE/../win" && pwd -W 2>/dev/null || pwd)/conc.py
n=0; RC=0
for spec in "$@"; do
  IFS=: read k ring turbo rt secs <<< "$spec"
  n=$((n + 1))
  "$LIB_PY" "$PYSCRIPT" --exe "$BINDIR/p3pc.exe" --k "$k" --ring "$ring" --turbo "$turbo" --rt "$rt" --secs "${secs:-40}" --tag "$TAG-$n" --idle-wait "${CONC_IDLE_WAIT:-120}" $(for e in ${CONC_ENV:-}; do printf -- '--env %s ' "$e"; done) &
  PID=$!
  llib_lock_add_pid "$SLOT" "$(llib_winpid $PID)"
  wait $PID || RC=$?
  # a tripped or forced run: stop the batch (the next one would add to whatever wedged)
  if [ "$RC" != 0 ]; then echo "conc.sh: spec $spec ended with status $RC: the rest of the batch is not run"; break; fi
  sleep 5
done
exit $RC
