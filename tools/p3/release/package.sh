#!/bin/bash
# Makes one release package of Orpheus: Orpheus-<version>-<target>.zip, from the build's executable (and, for Windows, the SDL3 and FFmpeg DLLs it loads).
# docs/RELEASING.md says where this fits. Run it where the build products are (the build container: it needs python3, and llvm-strip / llvm-objdump
# for Windows, strip / readelf for Linux); it writes nothing into the repository.
#
#   tools/p3/release/package.sh --target windows-x64|windows-i386|linux-i386 --version v0.1.0 --exe BUILD/p3pc[.exe] --out DIR
#                               [--dlls /opt/p4win64/bin] [--llvm-mingw /opt/llvm-mingw] [--symbols DIR] [--commit SHA]
#
# The zip holds one folder, Orpheus-<version>-<target>/:
#   p3pc[.exe]  (+ SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll)    the port and the libraries it loads; the executable has its debug info stripped
#   QUICKSTART.txt LICENSE NOTICE THIRD_PARTY.md VERSION.txt
#   recomplauncher.json                                                     RecompLauncher's setup file, next to the program (https://recomplauncher.com)
#   LICENSES/ third_party/licenses/ third_party/miniz/LICENSE               the licence texts that THIRD_PARTY.md and NOTICE point at
#   source/  (Windows)                                                      the recipe and patch of the FFmpeg DLLs (LGPL: how to rebuild and replace them)
# No game data. --symbols DIR also keeps the unstripped executable there, named for the build id, so that a crash log's addresses can be resolved later.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
target= version= exe= out= dlls= llvm=${P4PC_LLVM_MINGW:-/opt/llvm-mingw} symbols= commit=
while [ $# -gt 0 ]; do
  case $1 in
    --target) target=$2; shift 2 ;; --version) version=$2; shift 2 ;; --exe) exe=$2; shift 2 ;; --out) out=$2; shift 2 ;;
    --dlls) dlls=$2; shift 2 ;; --llvm-mingw) llvm=$2; shift 2 ;; --symbols) symbols=$2; shift 2 ;; --commit) commit=$2; shift 2 ;;
    *) echo "package.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
case $target in windows-x64|windows-i386|linux-i386) ;; *) echo "package.sh: --target windows-x64|windows-i386|linux-i386" >&2; exit 2 ;; esac
case $version in v[0-9]*.[0-9]*.[0-9]*) ;; *) echo "package.sh: --version vX.Y.Z" >&2; exit 2 ;; esac
[ -f "$exe" ] || { echo "package.sh: no executable $exe" >&2; exit 2; }
[ -n "$out" ] || { echo "package.sh: --out DIR" >&2; exit 2; }
[ -n "$commit" ] || commit=$(git -C "$repo" rev-parse HEAD 2> /dev/null || echo unknown)
name=Orpheus-$version-$target
stage=$out/stage/$name
mkdir -p "$out"
rm -rf "$stage"; mkdir -p "$stage/LICENSES" "$stage/third_party/licenses" "$stage/third_party/miniz"
win=0; case $target in windows-*) win=1 ;; esac

# --- the executable, stripped of debug info (the unstripped one is kept under --symbols)
if [ $win = 1 ]; then
  exe_name=p3pc.exe
  [ -d "$dlls" ] || { echo "package.sh: --dlls DIR (SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll)" >&2; exit 2; }
  "$llvm/bin/llvm-strip" --strip-debug -o "$stage/$exe_name" "$exe"
  for d in SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll; do cp "$dlls/$d" "$stage/$d"; done
  # only the shipped DLLs and the system ones may be imported (no MinGW runtime DLL)
  bad=
  for d in $("$llvm/bin/llvm-objdump" -p "$stage/$exe_name" | sed -n 's/^ *DLL Name: *//p' | sed 's/[[:space:]]*$//'); do
    case $(echo "$d" | tr 'A-Z' 'a-z') in
      sdl3.dll|avcodec-61.dll|avutil-59.dll|swscale-8.dll|kernel32.dll|user32.dll|api-ms-win-crt-*.dll) ;;
      *) bad="$bad $d" ;;
    esac
  done
  [ -z "$bad" ] || { echo "package.sh: $exe_name imports$bad" >&2; exit 1; }
  mkdir -p "$stage/source"
  cp "$repo/ci/win32/build_deps.sh" "$repo/ci/ffmpeg-7.1.1-hca-window-alignment.patch" "$stage/source/"
  cat > "$stage/source/README.txt" << 'EOF'
The FFmpeg libraries in this package (avcodec-61.dll, avutil-59.dll, swscale-8.dll) are FFmpeg 7.1.1, licensed LGPL-2.1-or-later (the text is
third_party/licenses/FFmpeg-LGPL-2.1.txt), configured with --disable-everything and only the decoders the game's movies and music use, with the one
patch next to this file. Source: https://ffmpeg.org/releases/ffmpeg-7.1.1.tar.xz (sha256 733984395e0dbbe5c046abda2dc49a5544e7e0e1e2366bba849222ae9e3a03b1).
build_deps.sh is the recipe (sh build_deps.sh <prefix> <llvm-mingw dir> [x86_64-w64-mingw32]): it downloads that source and SDL 3.2.10 (zlib licence),
applies the patch and builds the DLLs. They are shared libraries: build your own with the same recipe or a modified FFmpeg of the same version
and put the DLLs beside p3pc.exe to replace these. The project's own source is at https://github.com/Raikaru/Orpheus (MIT, see LICENSE and NOTICE).
EOF
else
  exe_name=p3pc
  strip --strip-debug -o "$stage/$exe_name" "$exe"
  chmod 755 "$stage/$exe_name"
fi
if [ -n "$symbols" ]; then
  mkdir -p "$symbols"
  bid=$(printf '%s' "$commit" | cut -c1-12)
  cp "$exe" "$symbols/$name-$bid-$exe_name"
fi

# --- the texts
cp "$repo/docs/QUICKSTART.txt" "$stage/QUICKSTART.txt"
cp "$repo/LICENSE" "$repo/NOTICE" "$repo/THIRD_PARTY.md" "$stage/"
cp "$repo/recomplauncher.json" "$stage/recomplauncher.json"
cp "$repo"/LICENSES/* "$stage/LICENSES/"
cp "$repo"/third_party/licenses/* "$stage/third_party/licenses/"
cp "$repo/third_party/miniz/LICENSE" "$stage/third_party/miniz/LICENSE"
{
  printf 'Orpheus %s (%s)\n' "$version" "$target"
  printf 'built from https://github.com/Raikaru/Orpheus commit %s\n' "$commit"
  case $target in
    windows-x64) echo 'compiler: llvm-mingw x86_64-w64-mingw32 (UCRT), clang 23.1.3' ;;
    windows-i386) echo 'compiler: llvm-mingw i686-w64-mingw32 (UCRT), clang 23.1.3' ;;
    linux-i386) echo 'compiler: clang 19.1.7 (Debian 13 trixie), i386' ;;
  esac
  printf 'early and incomplete: no game data is included; you need your own disc image of Persona 3 FES (USA), see QUICKSTART.txt\n'
} > "$stage/VERSION.txt"

# --- the zip: one folder, fixed order and times (so the same files make the same zip), Unix modes kept
python3 - "$stage" "$out/$name.zip" << 'EOF'
import os, sys, zipfile
root, dest = sys.argv[1], sys.argv[2]
epoch = (2026, 1, 1, 0, 0, 0)
top = os.path.basename(root)
files = []
for d, dirs, names in os.walk(root):
    dirs.sort()
    for n in sorted(names):
        files.append(os.path.join(d, n))
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in sorted(files):
        rel = top + "/" + os.path.relpath(f, root).replace(os.sep, "/")
        info = zipfile.ZipInfo(rel, epoch)
        info.compress_type = zipfile.ZIP_DEFLATED
        exe = os.path.basename(f) == "p3pc"
        info.external_attr = ((0o755 if exe else 0o644) | 0o100000) << 16
        with open(f, "rb") as fh:
            z.writestr(info, fh.read(), compresslevel=9)
EOF
ls -l "$out/$name.zip"
sha256sum "$out/$name.zip"
