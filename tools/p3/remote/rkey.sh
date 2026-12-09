#!/bin/bash
# Sourced by rbuild.sh and rrun.sh: which checkout this user builds, and the names that follow from it (docs/p3/REMOTE.md).
#
#   ORPHEUS_REPO      the checkout: $ORPHEUS_REPO, else the git checkout of the current directory (as lbuild.sh), else the one this script sits in, else the main checkout
#   REPO_KEY          <worktree name>-<6 hex of its path>, the key lbuild.sh uses for its build directory
#   HOME_DIR          the directory on the build host that holds this checkout's tree: $ORPHEUS_HOME_DIR, else orpheus-<REPO_KEY> (src/, the builds, the inputs, the container name:
#                     two users never write each other's sources, which they did when every rbuild.sh synced into ~/orpheus/src)
#   OUT               where the binaries and logs land: $ORPHEUS_REMOTE_OUT, else <remote>/out/<HOME_DIR> (rrun.sh runs the binary of the same checkout)
#
# The host lock stays one for the whole host (~/orpheus/.build.lock, rbuild.sh takes it before it syncs anything).
HERE=${HERE:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
# The site's own settings (docs/p3/REMOTE.md "Configuration"): a shell file, $ORPHEUS_HOSTS_CONF or ~/.config/orpheus/hosts.sh, that sets the host variables (ORPHEUS_BUILD_HOST, ORPHEUS_BUILD_HOSTS,
# ORPHEUS_RUN_HOSTS, ORPHEUS_PICTURE_HOST, ORPHEUS_BUSY_PGREP, ...) and may define orpheus_host_cfg HOST (see hosts.example.sh). ORPHEUS_WORK is the local work area: fetched binaries (remote/out),
# run records, screenshots (orpheus-shots), saves (orpheus-saves) and the like. Nothing here names a host or a path of its own.
_hosts_conf=${ORPHEUS_HOSTS_CONF:-$HOME/.config/orpheus/hosts.sh}
[ -f "$_hosts_conf" ] && . "$_hosts_conf"
ORPHEUS_WORK=${ORPHEUS_WORK:-$HOME/orpheus-work}
export ORPHEUS_WORK
# gate_env FLAG: the environment words that tell a host's scripts (rbuild-probe.sh, rrun-slot.sh) whether and how to refuse to start while another project's job is running there
gate_env() { printf 'BUSY_GATE=%s ORPHEUS_BUSY_PGREP=%q ORPHEUS_BUSY_LOCKS=%q' "${1:-0}" "${ORPHEUS_BUSY_PGREP:-}" "${ORPHEUS_BUSY_LOCKS:-}"; }
if [ -z "${ORPHEUS_REPO:-}" ]; then
  _top=$(git rev-parse --show-toplevel 2>/dev/null || true)
  if [ -n "$_top" ] && [ -f "$_top/CMakeLists.txt" ] && [ -d "$_top/tools/p3" ]; then ORPHEUS_REPO=$_top
  elif [ -f "$HERE/../../../CMakeLists.txt" ] && [ -d "$HERE/../../../tools/p3" ]; then ORPHEUS_REPO=$(cd "$HERE/../../.." && pwd)
  else echo "rkey.sh: not inside an Orpheus checkout: run from one, or set ORPHEUS_REPO" >&2; return 2 2> /dev/null || exit 2; fi
fi
export ORPHEUS_REPO
_repo_w=$(cd "$ORPHEUS_REPO" && { pwd -W 2>/dev/null || pwd; })
_name=$(basename "$_repo_w" | tr -c 'A-Za-z0-9._\n-' '_')
_hash=$(printf '%s' "${_repo_w,,}" | sha1sum | cut -c1-6)
REPO_KEY=$_name-$_hash
HOME_DIR=${ORPHEUS_HOME_DIR:-orpheus-${REPO_KEY#orpheus-}}
OUT=${ORPHEUS_REMOTE_OUT:-$ORPHEUS_WORK/remote/out/$HOME_DIR}
