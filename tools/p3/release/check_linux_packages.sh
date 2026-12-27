#!/bin/bash
# The release check for the Linux zips: each one STARTS in bare containers of the distributions players use, with nothing installed for it
# (no FFmpeg, no SDL, no desktop). It needs no disc image. tools/p3/release/test_linux64.sh then plays the game with a desktop's libraries.
#
#   tools/p3/release/check_linux_packages.sh ZIP...        (the linux-x64 and linux-i386 zips of one release)
#
# Per distribution and zip:
#   * linux-x64: the bare image. `p3pc --version` must run, the four libraries must be the ones in the folder, `orpheus-mods --help` must run.
#   * linux-i386: (a) the bare image, which has no 32-bit C library: `p3pc` must fail AND say which download to take;
#                 (b) the image with the 32-bit C library alone: `p3pc --version` must run and load the four libraries from the folder.
# The distributions: DISTROS="ubuntu2204 ubuntu2404 ubuntu2604 debian fedora arch steamos" (default: all). Ubuntu 22.04 is the glibc floor (2.35).
# Needs podman or docker (PODMAN=docker), python3, and network access to pull the images and to add the 32-bit C library (the checks
# themselves have no network). One distribution at a time; with REMOVE_IMAGES=1 the images this run pulled or built are removed again
# (by name, never a prune). Work files go to WORK (default: ./linux-bare-check). Exit 0 = every line says OK.
set -uo pipefail
[ $# -gt 0 ] || { echo "usage: check_linux_packages.sh ZIP..." >&2; exit 2; }
pm=${PODMAN:-podman}
work=${WORK:-$PWD/linux-bare-check}
distros=${DISTROS:-ubuntu2204 ubuntu2404 ubuntu2604 debian fedora arch steamos}
init=; [ "$(basename "$pm")" = podman ] && init=--init
mkdir -p "$work" && work=$(cd "$work" && pwd)

zips=()
for z in "$@"; do
  [ -f "$z" ] || { echo "check_linux_packages: no file $z" >&2; exit 2; }
  case $z in
    *-linux-x64.zip|*-linux-i386.zip) ;;
    *) echo "check_linux_packages: not a Linux package: $z" >&2; exit 2 ;;
  esac
  zips+=("$(cd "$(dirname "$z")" && pwd)/$(basename "$z")")
done

# unzip as `unzip` does: the modes of the archive are kept
for z in "${zips[@]}"; do
  python3 - "$z" "$work/pkg" << 'EOF' || exit 2
import os, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
for i in z.infolist():
    if i.filename.endswith("/"):
        continue
    p = os.path.join(sys.argv[2], i.filename)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(z.read(i))
    os.chmod(p, ((i.external_attr >> 16) & 0o777) or 0o644)
EOF
done

image_of() {
  case $1 in
    ubuntu2204) echo docker.io/library/ubuntu:22.04 ;;
    ubuntu2404) echo docker.io/library/ubuntu:24.04 ;;
    ubuntu2604) echo docker.io/library/ubuntu:26.04 ;;
    debian) echo docker.io/library/debian:stable-slim ;;
    fedora) echo docker.io/library/fedora:latest ;;
    arch) echo docker.io/library/archlinux:latest ;;
    steamos) echo ghcr.io/steamdeckhomebrew/holo-base:latest ;;
    *) return 1 ;;
  esac
}
libc32_of() {   # the one command that adds the 32-bit C library
  case $1 in
    ubuntu*|debian) echo 'dpkg --add-architecture i386 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends libc6:i386' ;;
    fedora) echo 'dnf -y --setopt=install_weak_deps=False install glibc.i686' ;;
    arch) echo 'printf "\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n" >> /etc/pacman.conf && pacman -Sy --noconfirm --needed lib32-glibc' ;;
    steamos) echo 'pacman -Sy --noconfirm --needed lib32-glibc' ;;
  esac
}

run() {   # run IMAGE PACKAGE_DIR SCRIPT
  timeout -s KILL 300 $pm run --rm $init --network=none --security-opt label=disable -v "$2":/pkg:ro "$1" sh -c "cd /pkg || exit 9
$3" 2>&1
}

# what a package that starts looks like: it is bare (no FFmpeg, no SDL anywhere in the system), --version runs, and the libraries are the folder's
starts='
for l in libavcodec libavutil libswscale libSDL3; do
  [ -z "$(find /usr /lib* -name "$l.so*" 2>/dev/null | head -1)" ] || { echo "FAIL: the image is not bare: it has $l"; exit 1; }
done
out=$(./p3pc --version 2>&1) || { echo "FAIL: p3pc --version: exit $?: $(echo "$out" | head -3 | tr "\n" " ")"; exit 1; }
case $out in "Orpheus "*) ;; *) echo "FAIL: p3pc --version printed: $out"; exit 1 ;; esac   # (a release says "Orpheus vX.Y.Z ...", a test build does not)
bin=./p3pc; [ -f p3pc-i386 ] && bin=./p3pc-i386
deps=$(ldd "$bin" 2>&1)
for l in libSDL3.so.0 libavcodec.so.61 libavutil.so.59 libswscale.so.8; do
  echo "$deps" | grep -q "$l => /pkg/" || { echo "FAIL: $l does not come from the package: $(echo "$deps" | grep "$l" | tr -d "\t")"; exit 1; }
done
if [ -f orpheus-mods ]; then
  m=$(./orpheus-mods --help 2>&1) || { echo "FAIL: orpheus-mods --help: $(echo "$m" | head -2 | tr "\n" " ")"; exit 1; }
fi
echo "OK: $(echo "$out" | head -1)"
'
# the 32-bit package where nothing can run it: it has to say so
says='
out=$(./p3pc --version 2>&1); rc=$?
if [ $rc != 0 ] && echo "$out" | grep -q "linux-x64.zip"; then echo "OK: exit $rc, and it says which download to take"; else echo "FAIL: exit $rc: $(echo "$out" | head -3 | tr "\n" " ")"; exit 1; fi
'

bad=0
report() { echo "$1"; case $1 in *": OK"*) ;; *) bad=1 ;; esac; }
for d in $distros; do
  img=$(image_of "$d") || { echo "check_linux_packages: unknown distribution $d" >&2; exit 2; }
  pulled=
  if ! $pm image inspect "$img" > /dev/null 2>&1; then
    $pm pull -q "$img" > /dev/null 2> "$work/pull-$d.log" || { report "$d: FAIL: cannot pull $img ($(tail -n 1 "$work/pull-$d.log"))"; continue; }
    pulled=1
  fi
  img32=
  for z in "${zips[@]}"; do
    name=$(basename "$z" .zip); pkg=$work/pkg/$name
    [ -d "$pkg" ] || { report "$d: $name: FAIL: the zip does not hold one folder $name"; continue; }
    case $name in
      *-linux-x64) report "$d: $name: $(run "$img" "$pkg" "$starts" | tail -n 1)" ;;
      *-linux-i386)
        report "$d: $name, no 32-bit C library: $(run "$img" "$pkg" "$says" | tail -n 1)"
        if [ -z "$img32" ]; then
          img32=localhost/orpheus-bare32-$d
          printf 'FROM %s\nRUN %s\n' "$img" "$(libc32_of "$d")" > "$work/Containerfile.$d"
          $pm build -t "$img32" -f "$work/Containerfile.$d" "$work" > "$work/build32-$d.log" 2>&1 || img32=none
        fi
        if [ "$img32" = none ]; then report "$d: $name, 32-bit C library only: FAIL: the image did not build ($work/build32-$d.log)"
        else report "$d: $name, 32-bit C library only: $(run "$img32" "$pkg" "$starts" | tail -n 1)"; fi ;;
    esac
  done
  if [ "${REMOVE_IMAGES:-0}" = 1 ]; then
    [ -n "$img32" ] && [ "$img32" != none ] && $pm rmi "$img32" > /dev/null 2>&1
    [ -n "$pulled" ] && $pm rmi "$img" > /dev/null 2>&1
  fi
done
[ $bad = 0 ] && echo "check_linux_packages: all OK" || echo "check_linux_packages: FAILED"
exit $bad
