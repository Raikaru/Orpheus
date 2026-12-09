#!/bin/bash
# Runs ON a build host (rbuild.sh sends it on stdin: `ssh HOST 'BUSY_GATE=1 bash -s' < rbuild-probe.sh`; nothing is installed): may an Orpheus build start here now? One line:
#   FREE            the host lock (~/orpheus/.build.lock) is not held and, when BUSY_GATE=1, no other project's job is active (ORPHEUS_BUSY_PGREP / ORPHEUS_BUSY_LOCKS)
#   BUSY <why>      another Orpheus build holds the lock, or the busy gate says another project's job is active
#   NOSETUP <why>   no podman, no localhost/p4pc-ci image, or the disk guard: ~/orpheus is over ORPHEUS_DISK_LIMIT_GB (25; Izanagi's rule is 30 GB in all, docs/p3/REMOTE.md "Disk limits")
# GATE_ONLY=1 answers only the busy-gate question (rbuild.sh asks again once it holds the lock).
# The gate is the one of rrun-slot.sh: a process matching ORPHEUS_BUSY_PGREP (a pgrep -f pattern, written with a bracket, `[r]emote_job`, so that it does not match the ssh command line that carries it),
# or a lock file of ORPHEUS_BUSY_LOCKS that is held. The script comes in on stdin, so the process list does not contain it.
O=$HOME/orpheus
[ -f "$O/storage.conf" ] && export CONTAINERS_STORAGE_CONF=$O/storage.conf
# --- disk guard (the same text in rrun-slot.sh, rrun-remote.sh, rbuild-probe.sh and rbuild-remote.sh): Izanagi's rule (12/6) is ~/orpheus under 30 GB on every host. Nothing starts while it is over
# ORPHEUS_DISK_LIMIT_GB (default 25: the 5 GB between is what the runs that are already going may still write). du -x: one filesystem, so the container overlay mounts under ~/orpheus are not counted twice.
dg_mb() { du -sxm "$HOME/orpheus" 2> /dev/null | awk '{ n = $1 } END { print n + 0 }'; }
dg_gb() { awk -v m="$1" 'BEGIN { printf "%.1f", m / 1024 }'; }
dg_check() {   # dg_check [short]: 0 = under the limit; else prints why (and, unless `short`, the largest directories) and returns 1
  local lim=${ORPHEUS_DISK_LIMIT_GB:-25} mb
  mb=$(dg_mb)
  [ "$mb" -le $((lim * 1024)) ] && return 0
  echo "disk guard: ~/orpheus on $(hostname) is $(dg_gb "$mb") GB (du -sx), over the $lim GB limit (the rule is 30 GB in all)"
  [ "${1:-}" = short ] || { echo "disk guard: the largest directories (du -x, MB):"; du -xm --max-depth=2 "$HOME/orpheus" 2> /dev/null | sort -rn | head -12 | sed 's/^/  /'; }
  return 1
}
busy_active() {   # prints why and returns 0 when another project's job is active on this host (BUSY_GATE=0: no such rule here)
  [ "${BUSY_GATE:-0}" = 1 ] || return 1
  if [ -n "${ORPHEUS_BUSY_PGREP:-}" ] && pgrep -f "$ORPHEUS_BUSY_PGREP" > /dev/null 2>&1; then echo "another project's job is running (process matching ORPHEUS_BUSY_PGREP)"; return 0; fi
  local pat l rc
  for pat in ${ORPHEUS_BUSY_LOCKS:-}; do   # lock files of the other project (paths or globs; $HOME and ~/ are the host's): held = flock -n fails on a read-only open, released at once; never created, written or removed
    pat=${pat//\$HOME/$HOME}; pat=${pat/#\~\//$HOME/}
    for l in $pat; do
      [ -e "$l" ] || continue
      ( exec 8< "$l" || exit 2; flock -n 8 ); rc=$?
      if [ $rc = 1 ]; then echo "another project's job holds $l"; return 0; fi
    done
  done
  return 1
}
if [ "${GATE_ONLY:-0}" = 1 ]; then
  why=$(busy_active) && echo "BUSY $why" || echo FREE
  exit 0
fi
command -v podman > /dev/null || { echo "NOSETUP no podman"; exit 0; }
podman image exists "${ORPHEUS_IMAGE:-localhost/p4pc-ci}" 2> /dev/null || { echo "NOSETUP no image ${ORPHEUS_IMAGE:-localhost/p4pc-ci}"; exit 0; }
why=$(dg_check short) || { echo "NOSETUP $why"; exit 0; }
mkdir -p "$O"
( exec 8>> "$O/.build.lock" && flock -n 8 ) || { echo "BUSY another Orpheus build holds ~/orpheus/.build.lock"; exit 0; }
why=$(busy_active) && { echo "BUSY $why"; exit 0; }
echo FREE
