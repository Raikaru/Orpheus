#!/bin/bash
# Fetch what the Windows build needs under $P3W_TOOLS (default $HOME/p3win-tools): the llvm-mingw toolchain, and SDL3 and FFmpeg built for it.
# Run from Git Bash. MSYS2 (default C:/msys64) supplies make, patch, nasm and diffutils for the FFmpeg build (pacman -S make patch diffutils
# mingw-w64-x86_64-nasm). docs/p3/WINDOWS.md.
#
#   tools/p3/win/setup.sh [--x64] [--p4 <Persona 4 decomp git dir> --izanagi <Izanagi git dir>] [--izrwc <Izanagi git dir with the rwclean pin>]
#
# --x64 also builds SDL3 and FFmpeg for x86_64-w64-mingw32 (p4win64) for the 64-bit build.
#
# With --p4 and --izanagi it also extracts the two read-only build inputs of the P4 RenderWare library (BUILDING.md) from those repositories
# (`git archive`, at the pins; nothing is committed anywhere). With --izrwc it extracts the Izanagi RenderWare clean layer (src/rwclean, tools/rw_clean_bind.py, config/rw_clean.json)
# at the commit of config/rwclean_pin.txt into $P3W_TOOLS/izrwc (docs/p3/RWCLEAN.md).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && { pwd -W 2>/dev/null || pwd; })
tools=${P3W_TOOLS:-$HOME/p3win-tools}
msys=${MSYS2:-C:/msys64}
LLVM_MINGW_RELEASE=20261006
LLVM_MINGW_SHA256=317492c456aa27ee607a5919f1d2d38dcdc1112516a24d0bf4b00d078f52d17a   # the ucrt-x86_64 zip
# the public commits of Raikaru/Persona4-Decompilation (the tree of Izanagi's old pin 18016afe, which a clone does not hold) and Raikaru/Izanagi (BUILDING.md)
P4_PIN=3a2814000d25d16a1aba5ece57d9a098814b0ccc
IZANAGI_PIN=5aea509f6fc47167f1119f420d34b235dd32b802
p4git=; izgit=; rwgit=; x64=0
while [ $# -gt 0 ]; do
  case $1 in --p4) p4git=$2; shift 2 ;; --izanagi) izgit=$2; shift 2 ;; --izrwc) rwgit=$2; shift 2 ;; --x64) x64=1; shift ;; *) echo "setup.sh: unknown argument $1" >&2; exit 2 ;; esac
done
mkdir -p "$tools"

if [ ! -x "$tools/llvm-mingw/bin/i686-w64-mingw32-clang.exe" ]; then
  zip=llvm-mingw-$LLVM_MINGW_RELEASE-ucrt-x86_64.zip
  curl -fsSL --retry 5 -o "$tools/$zip" "https://github.com/mstorsjo/llvm-mingw/releases/download/$LLVM_MINGW_RELEASE/$zip"
  echo "$LLVM_MINGW_SHA256  $tools/$zip" | sha256sum -c - >/dev/null || { echo "setup.sh: checksum mismatch for $zip" >&2; exit 1; }
  (cd "$tools" && unzip -q "$zip" && rm -rf llvm-mingw && mv "llvm-mingw-$LLVM_MINGW_RELEASE-ucrt-x86_64" llvm-mingw && rm "$zip")
fi

for triple in i686-w64-mingw32 x86_64-w64-mingw32; do
  case $triple in i686-w64-mingw32) dir=p4win32 ;; *) dir=p4win64; [ $x64 = 1 ] || continue ;; esac
  if [ ! -f "$tools/$dir/bin/SDL3.dll" ] || [ ! -f "$tools/$dir/bin/avcodec-61.dll" ]; then
    # ci/win32/build_deps.sh wants a POSIX shell with make, patch, nasm and sha256sum: MSYS2's bash, the toolchain first on PATH.
    cat > "$tools/deps-$dir.sh" <<EOF
export MSYSTEM=MSYS
export PATH=$tools/llvm-mingw/bin:/usr/bin:$msys/mingw64/bin:/c/Program\ Files/CMake/bin
cd "$root"
sh ci/win32/build_deps.sh "$tools/$dir" "$tools/llvm-mingw" $triple
EOF
    "$msys/usr/bin/bash.exe" "$tools/deps-$dir.sh"
  fi
done

if [ -n "$p4git" ] && [ ! -d "$tools/p4pin/src" ]; then
  mkdir -p "$tools/p4pin" && git -C "$p4git" archive "$P4_PIN" | tar -x -C "$tools/p4pin"
fi
if [ -n "$izgit" ] && [ ! -d "$tools/izanagi/tools" ]; then
  mkdir -p "$tools/izanagi" && git -C "$izgit" archive "$IZANAGI_PIN" | tar -x -C "$tools/izanagi"
fi
if [ -n "$rwgit" ]; then
  pin=$(awk '$1 == "commit" { print $2; exit }' "$root/config/rwclean_pin.txt")
  if [ "$(cat "$tools/izrwc.rev" 2>/dev/null || true)" != "$pin" ]; then
    rm -rf "$tools/izrwc" && mkdir -p "$tools/izrwc" && git -C "$rwgit" archive "$pin" src/rwclean tools/rw_clean_bind.py config/rw_clean.json | tar -x -C "$tools/izrwc" && echo "$pin" > "$tools/izrwc.rev"
  fi
fi
echo "setup.sh: $tools holds llvm-mingw, p4win32 (SDL3, FFmpeg)$( [ -d "$tools/p4pin/src" ] && echo ', p4pin')$( [ -d "$tools/izanagi/tools" ] && echo ', izanagi')"
