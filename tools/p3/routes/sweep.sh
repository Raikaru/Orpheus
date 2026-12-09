#!/bin/bash
# sweep.sh TAGBASE ROUTE PARAM VALUE... [-- rrun.sh args]
# One remote run (<remote>/rrun.sh) of ROUTE per VALUE, with ROUTE_PARAMS="PARAM=VALUE" (tools/p3/routes/flatten.py: `$PARAM` in the route files), at most $SWEEP_JOBS (default 4) at a time.
# The outputs land in <shots>/remote-TAGBASE-VALUE.out (rrun.sh); the last lines of each are summarised at the end:  VALUE  exit-code  last `[input_script]` line.
# SWEEP_EXTRA="NAME=VALUE ..." adds fixed parameters to every run (`LOST=exit`: the run ends with exit 7 at the first lost fight: the first attempt's outcome only).
# Example:  tools/p3/routes/sweep.sh o17pri tools/p3/routes/monorail-robust.route W 0 25 50 100 200 400 -- -t 300 --save-in <saves>/dorm-5-8-evening.save.tar
set -u
TAGBASE=$1; ROUTE=$2; PARAM=$3; shift 3
VALUES=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do VALUES+=("$1"); shift; done
[ "${1:-}" = "--" ] && shift
JOBS=${SWEEP_JOBS:-4}
SHOTS=${ORPHEUS_SHOTS:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-shots}
RRUN=${RRUN:-$(cd "$(dirname "$0")" && pwd)/../remote/rrun.sh}
export P4PC_TURBO=${P4PC_TURBO:-2}
export P4PC_INPUT_SCRIPT=$ROUTE
PIDS=()
for v in "${VALUES[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do sleep 2; done
  ( ROUTE_PARAMS="$PARAM=$v ${SWEEP_EXTRA:-}" "$RRUN" -n "$TAGBASE-$v" "$@" > "$SHOTS/sweep-$TAGBASE-$v.log" 2>&1; echo "rc=$?" >> "$SHOTS/sweep-$TAGBASE-$v.log" ) &
  PIDS+=($!)
  sleep 3
done
wait "${PIDS[@]}"
for v in "${VALUES[@]}"; do
  out=$SHOTS/remote-$TAGBASE-$v.out
  echo "== $v: $(tail -1 "$SHOTS/sweep-$TAGBASE-$v.log")  $(rg -c 'TRAP' "$out" 2>/dev/null) trap-lines"
  rg "^\[input_script\] (log|exit|DONE)|INPUT_SCRIPT FAIL" "$out" 2>/dev/null | tail -4
done
