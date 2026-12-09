#!/bin/bash
# rsetup.sh HOST [--private-store] [--image-from HOST2] [--iso FILE]
# Makes HOST a run host for rrun.sh, from nothing and re-creatably (<shared-host> is a trial host that may go away): everything lands under ~/orpheus on HOST.
#   1. ~/orpheus/{bin,run,run-owner,slots,home,iso}
#   2. --private-store: the container store of Orpheus lives in ~/orpheus/podman (a storage.conf there, which rrun-remote.sh / rrun-slot.sh use when it exists), so the host's own podman store is not
#      touched and `rm -rf ~/orpheus` removes everything (<shared-host>: root's store). Without it the image goes into the user's podman store (as on <build-host> and <picture-host>).
#   3. the container image localhost/p4pc-ci (Debian trixie, clang, i386 SDL3/Mesa): `podman save | zstd` from HOST2 (default <build-host>) through the local machine, `zstd -d | podman load` on HOST
#   4. the disc image ~/orpheus/iso/p3fes-usa.iso (4,594,302,976 bytes, SHA-1 0c596450c0fd021bde3120748ba448a25ffe5fa7): from the local machine's copy (--iso FILE, default the D: drive's), verified, never in a repo
#   5. a smoke test: `podman run --rm --network=none localhost/p4pc-ci true`, and rrun-slot.sh's probe
# Nothing outside ~/orpheus is written except (without --private-store) the podman store. No sudo.
set -euo pipefail
HOST=${1:?usage: rsetup.sh HOST [--private-store] [--image-from HOST2] [--iso FILE]}; shift
PRIV=0; SRC=${ORPHEUS_BUILD_HOST:-}; ISO=${ORPHEUS_ISO:-}
while [ $# -gt 0 ]; do
  case $1 in
    --private-store) PRIV=1 ;;
    --image-from) SRC=$2; shift ;;
    --iso) ISO=$2; shift ;;
    *) echo "rsetup.sh: unknown argument $1" >&2; exit 2 ;;
  esac
  shift
done
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ -n "$SRC" ] || { echo "rsetup.sh: no source host for the image: pass --image-from HOST or set ORPHEUS_BUILD_HOST" >&2; exit 2; }
[ -n "$ISO" ] || { echo "rsetup.sh: pass --iso FILE (your own disc image) or set ORPHEUS_ISO" >&2; exit 2; }
IMAGE=localhost/p4pc-ci
SHA1=0c596450c0fd021bde3120748ba448a25ffe5fa7
R() { ssh -o BatchMode=yes "$HOST" "$@"; }
echo "rsetup: $HOST: $(R 'hostname; uname -sr; nproc; free -g | awk "/Mem/ {print \$2 \" GB\"}"; df -h ~ | tail -1' | tr '\n' ' ')"
R 'mkdir -p orpheus/bin orpheus/run orpheus/run-owner orpheus/slots orpheus/home orpheus/iso'
if [ $PRIV = 1 ]; then
  R 'printf "[storage]\ndriver = \"overlay\"\ngraphroot = \"$HOME/orpheus/podman/graph\"\nrunroot = \"/run/orpheus-podman-$(id -u)\"\n" > orpheus/storage.conf.new && mv orpheus/storage.conf.new orpheus/storage.conf && cat orpheus/storage.conf'
fi
PODMAN='[ -f orpheus/storage.conf ] && export CONTAINERS_STORAGE_CONF=$HOME/orpheus/storage.conf; podman'
if R "$PODMAN image exists $IMAGE" 2> /dev/null; then echo "rsetup: image already on $HOST"
else
  echo "rsetup: copying the image $IMAGE from $SRC ($(ssh -o BatchMode=yes "$SRC" "podman image inspect $IMAGE --format '{{.Id}} {{.Size}} bytes'"))"
  t0=$(date +%s)
  ssh -o BatchMode=yes "$SRC" "podman save $IMAGE | nice -n 19 zstd -3 -T2 -c" | R "zstd -d -c | { $PODMAN load; }"
  echo "rsetup: image copy took $(( $(date +%s) - t0 )) s"
fi
R "$PODMAN image inspect $IMAGE --format 'image {{.Id}}'"
if R "[ -f orpheus/iso/p3fes-usa.iso ] && [ \"\$(stat -c %s orpheus/iso/p3fes-usa.iso)\" = 4594302976 ]"; then echo "rsetup: the disc image is already on $HOST"
else
  [ -f "$ISO" ] || { echo "rsetup: no disc image at $ISO (--iso FILE)" >&2; exit 1; }
  echo "rsetup: copying the disc image"
  t0=$(date +%s)
  R 'cat > orpheus/iso/p3fes-usa.iso.part' < "$ISO"
  got=$(R 'sha1sum orpheus/iso/p3fes-usa.iso.part | cut -c1-40')
  [ "$got" = "$SHA1" ] || { echo "rsetup: SHA-1 of the copy is $got, not $SHA1" >&2; exit 1; }
  R "mv orpheus/iso/p3fes-usa.iso.part orpheus/iso/p3fes-usa.iso && echo '$SHA1  p3fes-usa.iso' > orpheus/iso/p3fes-usa.iso.sha1"
  echo "rsetup: disc image copied and verified in $(( $(date +%s) - t0 )) s"
fi
R "$PODMAN run --rm --network=none $IMAGE true" && echo "rsetup: smoke test ok"
echo "rsetup: probe: $(R 'bash -s -- probe 2' < "$HERE/rrun-slot.sh")"
