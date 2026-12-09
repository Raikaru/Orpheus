#!/bin/bash
# rcache.sh [--host HOST] stats | size | clear
# The compiler cache of a build host (docs/p3/REMOTE.md "Compiler cache"): ~/orpheus/ccache = cc/ (ccache) + gen/ (the generated-output cache of tools/build_cache.py), one per host.
#   stats   ccache's statistics (the counters are those of the last build: rbuild-remote.sh zeroes them at the start of every build) and the size of both parts
#   size    only the sizes (du, MB)
#   clear   empties both parts (only while the host's build lock is free: it is taken for the duration); the next build on the host is a cold one
# HOST: <build-host> by default (ORPHEUS_BUILD_HOST); `<shared-host>` keeps its container store under ~/orpheus (storage.conf), handled here as in rbuild-remote.sh.
set -euo pipefail
HOST=${ORPHEUS_BUILD_HOST:-}
while [ $# -gt 0 ]; do
  case $1 in
    --host) HOST=$2; shift ;;
    -h|--help) sed -n 2,9p "$0"; exit 0 ;;
    stats|size|clear) CMD=$1 ;;
    *) echo "rcache.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
[ -n "${CMD:-}" ] || { sed -n 2,9p "$0"; exit 2; }
ssh -o BatchMode=yes "$HOST" "CMD=$CMD bash -s" << 'EOS'
set -euo pipefail
R=$HOME/orpheus/ccache
[ -f "$HOME/orpheus/storage.conf" ] && export CONTAINERS_STORAGE_CONF=$HOME/orpheus/storage.conf
mb() { du -sxm "$1" 2> /dev/null | awk '{ n = $1 } END { print n + 0 }'; }
case $CMD in
  size) echo "$(hostname): $R $(mb "$R") MB (cc $(mb "$R/cc") MB, gen $(mb "$R/gen") MB)" ;;
  stats)
    echo "$(hostname): $R $(mb "$R") MB (cc $(mb "$R/cc") MB, gen $(mb "$R/gen") MB; limits: 1 GB and 3.5 GB, trimmed by rbuild-remote.sh)"
    [ -d "$R/cc" ] && podman run --rm --security-opt label=disable -v "$R":/ccache -e CCACHE_DIR=/ccache/cc "${ORPHEUS_IMAGE:-localhost/p4pc-ci}" ccache --show-stats ;;
  clear)
    mkdir -p "$HOME/orpheus"
    exec 9> "$HOME/orpheus/.build.lock"
    flock -n 9 || { echo "$(hostname): a build holds ~/orpheus/.build.lock: nothing was removed"; exit 3; }
    rm -rf "$R/cc" "$R/gen"
    echo "$(hostname): compiler cache emptied ($(mb "$R") MB left)" ;;
esac
EOS
