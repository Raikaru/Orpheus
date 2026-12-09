#!/bin/bash
# perfrec.sh TAG BINNAME [PERIOD]   -- runs ON a Linux run host (<shared-host> as root, <picture-host> as the user), beside a game that rrun.sh started there.
# Waits for the game process /orpheus/bin/BINNAME (the container's view of the binary; pgrep -f "^/orpheus/bin/BINNAME"), then records its INSTRUCTIONS and CYCLES in user space
# (perf record -e instructions:u -e cycles:u -c PERIOD, CLOCK_MONOTONIC timestamps: the clock of P4PC_FLIP_TRACE) until the process ends, and writes
# ~/orpheus/perf-TAG.pPERIOD.txt.gz = `perf script --ns -F tid,time,event,ip,dso`. Nothing else is touched; the data file is removed. tools/p3/perf/perfcat.py reads the text.
# Dev measurement only: perf must be installed and perf_event_paranoid <= 2 for the user (root on <shared-host>).
TAG=$1; BIN=$2; PERIOD=${3:-250000}
case $TAG in *-cg) CALLERS=1 ;; esac   # a tag ending in -cg: call-graph mode (who calls the EE float helpers)
O=$HOME/orpheus
pid=
for i in $(seq 1 2400); do
  for c in $(pgrep -f "^/orpheus/bin/$BIN"); do
    # the game of THIS run: one of its ancestors' command line names the run directory (rrun-remote.sh: sh -c "... > /orpheus/run/TAG/run.out")
    a=$c
    for up in 1 2 3 4; do
      a=$(awk '/^PPid:/ {print $2}' /proc/$a/status 2>/dev/null)
      [ -n "$a" ] || break
      if tr '\0' ' ' < /proc/$a/cmdline 2>/dev/null | grep -q "run/$TAG/"; then pid=$c; break 2; fi
    done
  done
  [ -n "$pid" ] && break
  sleep 0.25
done
[ -n "$pid" ] || { echo "perfrec: no process for $BIN"; exit 1; }
echo "perfrec: pid $pid at $(date +%T)"
if [ -n "$CALLERS" ]; then
  # call graphs (frame pointers): the top frames of every sample, for who-calls-the-EE-float-helpers; printed gzip + base64 between two marker lines (read by tools/p3/perf/callers.py)
  perf record -q -e instructions:u -c "$PERIOD" --call-graph fp,16 -k CLOCK_MONOTONIC -t "$pid" -o "$O/perf-$TAG.data" > "$O/perf-$TAG.log" 2>&1
  echo "BASE64BEGIN"
  perf script -i "$O/perf-$TAG.data" --max-stack 3 -F ip,dso 2>> "$O/perf-$TAG.log" | gzip -3 | base64 -w 120
  echo "BASE64END"
  rm -f "$O/perf-$TAG.data"
  exit 0
fi
perf record -q -e instructions:u -e cycles:u -c "$PERIOD" -k CLOCK_MONOTONIC -t "$pid" -o "$O/perf-$TAG.data" > "$O/perf-$TAG.log" 2>&1
perf script -i "$O/perf-$TAG.data" --ns -F tid,time,event,ip,dso 2>> "$O/perf-$TAG.log" | gzip -1 > "$O/perf-$TAG.p$PERIOD.txt.gz"
rm -f "$O/perf-$TAG.data"
ls -l "$O/perf-$TAG.p$PERIOD.txt.gz"
