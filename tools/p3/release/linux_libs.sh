#!/bin/bash
# What the two Linux release packages carry beside the program, built against an old C library so that the packages start on every
# distribution with glibc 2.35 or newer (Ubuntu 22.04, Linux Mint 21 and everything later):
#
#   tools/p3/release/linux_libs.sh OUT
#     OUT/x86_64/prefix/lib/   libSDL3.so.0 libavcodec.so.61 libavutil.so.59 libswscale.so.8   (package.sh --libs, target linux-x64)
#     OUT/i386/prefix/lib/     the same four for the 32-bit package                            (package.sh --libs, target linux-i386)
#     OUT/tools/orpheus-mods   the mod tool, frozen (package.sh --tools, target linux-x64)
#
# The libraries are what ci/win32/build_deps.sh builds (SDL3 and the LGPL FFmpeg subset, pinned sources), here inside Ubuntu 22.04;
# the mod tool is tools/p3/orpheus_mods/freeze.py --check inside Python's own Debian 11 image. The game itself is built as before (the
# build image of BUILDING.md). Needs podman or docker (PODMAN=docker), network access for the images, their packages and the sources,
# and about 3 GB while it runs. Nothing is written outside OUT; every container is removed when it ends. The images are left (name them
# to `podman rmi` if the disk matters).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
out=${1:?usage: linux_libs.sh OUT_DIR}
pm=${PODMAN:-podman}
libs_image=${ORPHEUS_LIBS_IMAGE:-docker.io/library/ubuntu:22.04}
tool_image=${ORPHEUS_TOOL_IMAGE:-docker.io/library/python:3.13-slim-bullseye}
mkdir -p "$out/dl" "$out/tools" "$out/x86_64" "$out/i386"
out=$(cd "$out" && pwd)

# what SDL's back ends need to be compiled in (they are loaded at run time: the same set as ci/Dockerfile's)
devs="libasound2-dev libdbus-1-dev libdecor-0-dev libdrm-dev libegl-dev libgbm-dev libgl-dev libgles-dev libibus-1.0-dev libpipewire-0.3-dev
 libpulse-dev libsndio-dev libudev-dev libwayland-dev libx11-dev libxcursor-dev libxext-dev libxfixes-dev libxi-dev libxinerama-dev
 libxkbcommon-dev libxrandr-dev libxss-dev libxt-dev libxtst-dev libxv-dev libxxf86vm-dev"
tools="ca-certificates curl xz-utils make nasm patch cmake ninja-build pkg-config libwayland-bin clang"

for arch in x86_64 i386; do
  if [ $arch = i386 ]; then
    add="dpkg --add-architecture i386"; extra="gcc-multilib libc6-dev-i386"; list=; for d in $devs; do list="$list $d:i386"; done
  else
    add=true; extra="gcc g++ libc6-dev"; list=$(echo $devs)
  fi
  echo "linux_libs: $arch: SDL3 and FFmpeg in $libs_image (log: $out/$arch/build.log)"
  $pm run --rm -v "$repo":/src:ro -v "$out/$arch":/out -v "$out/dl":/dl -e DEBIAN_FRONTEND=noninteractive "$libs_image" sh -c "
    set -e
    $add
    apt-get update
    apt-get install -y --no-install-recommends $tools $extra $list
    P4PC_DL_CACHE=/dl sh /src/ci/win32/build_deps.sh /out/prefix /usr $arch-linux-gnu
    rm -rf /out/deps-build-$arch-linux-gnu
  " > "$out/$arch/build.log" 2>&1 || { tail -n 40 "$out/$arch/build.log" >&2; echo "linux_libs: $arch failed" >&2; exit 1; }
  for l in libSDL3.so.0 libavcodec.so.61 libavutil.so.59 libswscale.so.8; do
    [ -e "$out/$arch/prefix/lib/$l" ] || { echo "linux_libs: $arch: no $l" >&2; exit 1; }
  done
done

echo "linux_libs: orpheus-mods in $tool_image (log: $out/tools/build.log)"
$pm run --rm -v "$repo":/src:ro -v "$out/tools":/out -e DEBIAN_FRONTEND=noninteractive -e PYTHONDONTWRITEBYTECODE=1 "$tool_image" sh -c '
  set -e
  apt-get update
  apt-get install -y --no-install-recommends binutils
  pip install --no-cache-dir pyinstaller=="$(sed -n "s/^PYINSTALLER = \"\(.*\)\"/\1/p" /src/tools/p3/orpheus_mods/freeze.py)"
  python3 /src/tools/p3/orpheus_mods/freeze.py /out --check
' > "$out/tools/build.log" 2>&1 || { tail -n 40 "$out/tools/build.log" >&2; echo "linux_libs: orpheus-mods failed" >&2; exit 1; }
[ -x "$out/tools/orpheus-mods" ] || { echo "linux_libs: no orpheus-mods" >&2; exit 1; }
echo "linux_libs: done: $out/x86_64/prefix/lib $out/i386/prefix/lib $out/tools"
