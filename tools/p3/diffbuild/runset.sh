#!/bin/bash
# runset.sh TAG BIN "routes" [rrun extra args]: run each route with the binary, 4 at a time (the first alone for a few seconds: the binary is copied to the run host once)
TAG=$1; BIN=$2; ROUTES=$3; shift 3
set -- "$@"
first=1
for r in $ROUTES; do
  bash "$(dirname "${BASH_SOURCE[0]}")/run.sh" $TAG $BIN $r "$@" &
  if [ $first = 1 ]; then first=0; sleep 40; fi
  while [ $(jobs -rp | wc -l) -ge 4 ]; do sleep 2; done
done
wait
