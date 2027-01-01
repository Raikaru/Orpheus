#!/bin/bash
# Makes one release package of Orpheus: Orpheus-<version>-<target>.zip, from the build's executable (and, for Windows, the SDL3 and FFmpeg DLLs it loads).
# docs/RELEASING.md says where this fits. Run it where the build products are (the build container: it needs python3, and llvm-strip / llvm-objdump
# for Windows, strip / readelf for Linux); it writes nothing into the repository.
#
#   tools/p3/release/package.sh --target windows-x64|linux-i386|linux-x64 --version v0.1.0 --exe BUILD/p3pc[.exe] --out DIR
#                               [--dlls /opt/p4win64/bin] [--libs PREFIX/lib] [--tools DIR] [--python-embed ZIP] [--llvm-mingw /opt/llvm-mingw] [--symbols DIR] [--commit SHA]
#
# Linux (both targets): --libs and --tools come from `tools/p3/release/linux_libs.sh OUT` (built against an old glibc): --libs OUT/<x86_64|i386>/prefix/lib,
# --tools OUT/tools (linux-x64). The script refuses a package that asks the system for more than glibc's own libraries, or for a glibc newer than 2.35
# (GLIBC_FLOOR); tools/p3/release/check_linux_packages.sh then starts the zips in bare distribution containers.
#
# The zip holds one folder, Orpheus-<version>-<target>/:
#   p3pc[.exe]  (+ SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll)    the port and the libraries it loads; the executable has its debug info stripped
#   pcsx2-orpheus.exe  (Windows)                                            the launcher Aemulus Package Manager is pointed at instead of p3pc.exe: its picker wants a name
#               containing "pcsx2", and any name but "pcsx2.exe" gets the command line that names the disc image (docs/MODS.md step 4). It starts the
#               p3pc.exe beside it with the arguments, folder and environment it was given and exits with the game's exit code
#               (src/platform/win32/pcsx2_orpheus.c); a dependency of p3pc, stripped of debug info like it
#               (Linux: + libSDL3.so.0 libavcodec.so.61 libavutil.so.59 libswscale.so.8 beside the program, found first through its RUNPATH $ORIGIN. linux-i386: the
#               program is p3pc-i386, and p3pc is a short script that starts it, or says in one sentence that this system cannot run the 32-bit build)
#   orpheus-mods.exe orpheus-mods-files/  (windows-x64)                     the mod tool (docs/FIRST-MOD.md) as plain files: our starter (built beside p3pc.exe), CPython's
#               embeddable package from python.org (--python-embed, else $P4PC_PYTHON_EMBED, else downloaded to --out's dl/) and the tool's sources
#               (tools/p3/orpheus_mods/win_tool.py)
#   orpheus-mods  (linux-x64, with --tools DIR)                             the mod tool: one file made by tools/p3/orpheus_mods/freeze.py
#   QUICKSTART.txt LICENSE NOTICE THIRD_PARTY.md VERSION.txt
#   recomplauncher.json                                                     RecompLauncher's setup file, next to the program (https://recomplauncher.com)
#   LICENSES/ third_party/licenses/ third_party/miniz/LICENSE               the licence texts that THIRD_PARTY.md and NOTICE point at
#   source/                                                                 the recipe and patch of the FFmpeg and SDL3 libraries (LGPL: how to rebuild and replace them)
# No game data. --symbols DIR also keeps the unstripped executable there, named for the build id, so that a crash log's addresses can be resolved later.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
target= version= exe= out= dlls= libs= tools= python_embed= llvm=${P4PC_LLVM_MINGW:-/opt/llvm-mingw} symbols= commit=
while [ $# -gt 0 ]; do
  case $1 in
    --target) target=$2; shift 2 ;; --version) version=$2; shift 2 ;; --exe) exe=$2; shift 2 ;; --out) out=$2; shift 2 ;;
    --dlls) dlls=$2; shift 2 ;; --libs) libs=$2; shift 2 ;; --tools) tools=$2; shift 2 ;; --python-embed) python_embed=$2; shift 2 ;; --llvm-mingw) llvm=$2; shift 2 ;; --symbols) symbols=$2; shift 2 ;; --commit) commit=$2; shift 2 ;;
    *) echo "package.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
# (no windows-i386: there is no 32-bit Windows package, Windows needs to be 64-bit; the i386 Windows build stays as a check of the code)
case $target in windows-x64|linux-i386|linux-x64) ;; *) echo "package.sh: --target windows-x64|linux-i386|linux-x64" >&2; exit 2 ;; esac
case $version in v[0-9]*.[0-9]*.[0-9]*) ;; *) echo "package.sh: --version vX.Y.Z" >&2; exit 2 ;; esac
[ -f "$exe" ] || { echo "package.sh: no executable $exe" >&2; exit 2; }
[ -n "$out" ] || { echo "package.sh: --out DIR" >&2; exit 2; }
[ -n "$commit" ] || commit=$(git -C "$repo" rev-parse HEAD 2> /dev/null || echo unknown)
name=Orpheus-$version-$target
stage=$out/stage/$name
mkdir -p "$out"
rm -rf "$stage"; mkdir -p "$stage/LICENSES" "$stage/third_party/licenses" "$stage/third_party/miniz"
win=0; case $target in windows-*) win=1 ;; esac
glibc=      # (set below for the Linux targets; the Windows targets keep recomplauncher.json as it is)
floor=${GLIBC_FLOOR:-2.35}   # the oldest glibc a Linux package may ask for: Ubuntu 22.04, Linux Mint 21
newer_than() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -1)" = "$1" ]; }

# --- the executable, stripped of debug info (the unstripped one is kept under --symbols)
if [ $win = 1 ]; then
  exe_name=p3pc.exe
  [ -d "$dlls" ] || { echo "package.sh: --dlls DIR (SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll)" >&2; exit 2; }
  "$llvm/bin/llvm-strip" --strip-debug -o "$stage/$exe_name" "$exe"
  # The launcher a mod manager can be pointed at (docs/MODS.md "One-time setup"): built beside p3pc.exe as a dependency of that target
  # (cmake/p3/900-link.cmake), stripped of debug info like the game; the packages of both architectures hold it.
  launcher=$(dirname "$exe")/pcsx2-orpheus.exe
  [ -f "$launcher" ] || { echo "package.sh: no $launcher (pcsx2-orpheus.exe is a dependency of the p3pc target: cmake/p3/900-link.cmake)" >&2; exit 2; }
  "$llvm/bin/llvm-strip" --strip-debug -o "$stage/pcsx2-orpheus.exe" "$launcher"
  # The mod tool (docs/FIRST-MOD.md), x86-64 only: plain files, no self-unpacking program. Its starter is built beside p3pc.exe like the
  # launcher; win_tool.py puts it, the Python it loads and the tool's sources into the package.
  starter=$(dirname "$exe")/orpheus-mods.exe
  [ -f "$starter" ] || { echo "package.sh: no $starter (orpheus-mods.exe is a dependency of the p3pc target: cmake/p3/900-link.cmake)" >&2; exit 2; }
  python3 "$repo/tools/p3/orpheus_mods/win_tool.py" "$stage" --starter "$starter" --cache "${P4PC_DL_CACHE:-$out/dl}" ${python_embed:+--python-embed "$python_embed"}
  "$llvm/bin/llvm-strip" --strip-debug "$stage/orpheus-mods.exe"
  for d in SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll; do cp "$dlls/$d" "$stage/$d"; done
  # only the shipped DLLs and the system ones may be imported (no MinGW runtime DLL)
  bad=
  for e in $exe_name pcsx2-orpheus.exe orpheus-mods.exe; do
    for d in $("$llvm/bin/llvm-objdump" -p "$stage/$e" | sed -n 's/^ *DLL Name: *//p' | sed 's/[[:space:]]*$//'); do
      case $(echo "$d" | tr 'A-Z' 'a-z') in
        sdl3.dll|avcodec-61.dll|avutil-59.dll|swscale-8.dll|kernel32.dll|user32.dll|api-ms-win-crt-*.dll) ;;
        *) bad="$bad $e:$d" ;;
      esac
    done
  done
  [ -z "$bad" ] || { echo "package.sh: imports$bad" >&2; exit 1; }
  # every program says whose it is (the version resource of cmake/p3/900-link.cmake: Explorer's Details tab, Windows, virus scanners)
  for e in $exe_name pcsx2-orpheus.exe orpheus-mods.exe; do
    python3 -c 'import sys; d = open(sys.argv[1], "rb").read(); sys.exit(not all(s.encode("utf-16-le") in d for s in ("CompanyName", "Raikaru", "FileDescription", "ProductVersion")))' "$stage/$e" ||
      { echo "package.sh: $e has no version resource of ours" >&2; exit 1; }
  done
  mkdir -p "$stage/source"
  cp "$repo/ci/win32/build_deps.sh" "$repo/ci/ffmpeg-7.1-hca-window-alignment.patch" "$stage/source/"
  cat > "$stage/source/README.txt" << 'EOF'
The FFmpeg libraries in this package (avcodec-61.dll, avutil-59.dll, swscale-8.dll) are FFmpeg 7.1.6, licensed LGPL-2.1-or-later (the text is
third_party/licenses/FFmpeg-LGPL-2.1.txt), configured with --disable-everything and only the decoders the game's movies and music use, with the one
patch next to this file. Source: https://ffmpeg.org/releases/ffmpeg-7.1.6.tar.xz (sha256 d1406dea139dba8b99409d78222272fe25fe30cc5dad7e11c70874f45e4ed17f).
build_deps.sh is the recipe (sh build_deps.sh <prefix> <llvm-mingw dir> [x86_64-w64-mingw32]): it downloads that source and SDL 3.4.22 (zlib licence),
applies the patch and builds the DLLs. They are shared libraries: build your own with the same recipe or a modified FFmpeg of the same version
and put the DLLs beside p3pc.exe to replace these. The project's own source is at https://github.com/Raikaru/Orpheus (MIT, see LICENSE and NOTICE).
EOF
else
  exe_name=p3pc
  bin=$exe_name                        # the ELF file in the package
  case $target in
    linux-x64) machine='Advanced Micro Devices X86-64'; loader=ld-linux-x86-64.so.2; triple=x86_64-linux-gnu; arch=x86_64 ;;
    linux-i386) machine='Intel 80386'; loader=ld-linux.so.2; triple=i386-linux-gnu; arch=i386; bin=p3pc-i386 ;;
  esac
  strip --strip-debug -o "$stage/$bin" "$exe"
  chmod 755 "$stage/$bin"
  # SDL3 and the LGPL FFmpeg subset beside the program (its RUNPATH is $ORIGIN): the file the soname link points at, as a regular file named by its soname, so that the zip holds no symlink.
  # A player who prefers the distribution's SDL3 (3.2 or newer) deletes libSDL3.so.0 from the folder; the program finds the system's then.
  solibs="libSDL3.so.0 libavcodec.so.61 libavutil.so.59 libswscale.so.8"
  [ -d "$libs" ] || { echo "package.sh: --libs DIR (tools/p3/release/linux_libs.sh OUT, then OUT/$arch/prefix/lib: $solibs)" >&2; exit 2; }
  for l in $solibs; do
    [ -e "$libs/$l" ] || { echo "package.sh: no $libs/$l" >&2; exit 2; }
    cp -L "$libs/$l" "$stage/$l"
    strip --strip-unneeded "$stage/$l"
    chmod 755 "$stage/$l"
  done
  # the right machine, and for x86-64 a position independent executable (a non-PIE image sits below 64 MiB: docs/platform/linux.md)
  for f in $bin $solibs; do
    [ -n "$(readelf -h "$stage/$f" | grep "Machine: *$machine")" ] || { echo "package.sh: $f is not a $target file" >&2; exit 1; }
  done
  [ "$target" != linux-x64 ] || [ -n "$(readelf -h "$stage/$bin" | grep 'Type: *DYN')" ] || { echo "package.sh: $exe is not a position independent executable (docs/platform/linux.md)" >&2; exit 1; }
  # the program looks beside itself for its libraries, and nothing but the shipped ones and glibc's own may be needed
  [ -n "$(readelf -d "$stage/$bin" | grep 'R\(UN\)\?PATH.*\[\$ORIGIN\]')" ] || { echo "package.sh: $exe has no run path \$ORIGIN (cmake/p3/900-link.cmake)" >&2; exit 1; }
  bad=
  for f in $bin $solibs; do
    for n in $(readelf -d "$stage/$f" | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p'); do
      case " libc.so.6 libm.so.6 libdl.so.2 libpthread.so.0 librt.so.1 libgcc_s.so.1 $loader $solibs " in *" $n "*) ;; *) bad="$bad $f:$n" ;; esac
    done
  done
  [ -z "$bad" ] || { echo "package.sh: needs libraries that are neither shipped nor glibc's:$bad" >&2; exit 1; }
  # the oldest glibc the package runs with: the newest symbol version any of its files asks for (RecompLauncher tells a player whose glibc is older: recomplauncher.json system.linux.glibc)
  glibc=$(for f in $bin $solibs; do objdump -T "$stage/$f"; done | grep -o 'GLIBC_[0-9][0-9.]*' | sed 's/^GLIBC_//' | sort -uV | tail -1)
  [ -n "$glibc" ] || { echo "package.sh: no glibc version found" >&2; exit 1; }
  if newer_than "$glibc" "$floor"; then
    for f in $bin $solibs; do objdump -T "$stage/$f" | awk -v f="$f" '/GLIBC_/ { print f ": " $(NF-1) " " $NF }'; done | grep -F "GLIBC_$glibc" >&2
    echo "package.sh: asks for glibc $glibc, newer than the floor $floor (libraries: linux_libs.sh; program: src/platform/os/linux_glibc_floor.c)" >&2; exit 1
  fi
  mkdir -p "$stage/source"
  cp "$repo/ci/win32/build_deps.sh" "$repo/ci/ffmpeg-7.1-hca-window-alignment.patch" "$repo/tools/p3/release/linux_libs.sh" "$stage/source/"
  sed "s/@TRIPLE@/$triple/g; s/@PROGRAM@/$bin/g" > "$stage/source/README.txt" << 'EOF'
The libraries beside @PROGRAM@ (libSDL3.so.0, libavcodec.so.61, libavutil.so.59, libswscale.so.8) were built by build_deps.sh in this folder
(sh build_deps.sh <prefix> /usr @TRIPLE@, inside Ubuntu 22.04: linux_libs.sh):
* FFmpeg 7.1.6 (libavcodec, libavutil, libswscale), licensed LGPL-2.1-or-later (the text is third_party/licenses/FFmpeg-LGPL-2.1.txt), configured with
  --disable-everything and only the decoders the game's movies and music use, with the one patch next to this file. Source:
  https://ffmpeg.org/releases/ffmpeg-7.1.6.tar.xz (sha256 d1406dea139dba8b99409d78222272fe25fe30cc5dad7e11c70874f45e4ed17f).
* SDL 3.4.22 (libSDL3), zlib licence (third_party/licenses/SDL3-zlib.txt). Source: https://github.com/libsdl-org/SDL/releases/download/release-3.4.22/SDL3-3.4.22.tar.gz
  (sha256 60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbe3ec9427).
They are shared libraries: @PROGRAM@ finds them next to itself first (its RUNPATH is $ORIGIN). To replace the FFmpeg libraries, build your own with the same recipe or a
modified FFmpeg of the same version and put the files beside @PROGRAM@; to use your distribution's SDL3 (3.2 or newer) delete libSDL3.so.0 from this folder.
The project's own source is at https://github.com/Raikaru/Orpheus (MIT, see LICENSE and NOTICE).
EOF
  if [ "$target" = linux-i386 ]; then
    # A 64-bit system without the 32-bit C library cannot even start an i386 program ("cannot execute: required file not found"), and nothing inside it can
    # say so: this script can. It starts the program, or says which download to take.
    sed "s/@VERSION@/$version/g" > "$stage/$exe_name" << 'EOF'
#!/bin/sh
# Orpheus, the 32-bit build. The program is p3pc-i386 beside this file: this starts it, or says why it cannot.
here=$(dirname -- "$(readlink -f -- "$0" 2>/dev/null || echo "$0")")
[ -x "$here/p3pc-i386" ] || chmod +x "$here/p3pc-i386" 2>/dev/null
if ! why=$("$here/p3pc-i386" --version 2>&1 >/dev/null); then
    say="This is the 32-bit build of Orpheus, and this system cannot run it. Download the 64-bit build, Orpheus-@VERSION@-linux-x64.zip, from https://github.com/Raikaru/Orpheus/releases"
    printf '%s\n(%s)\n' "$say" "$why" >&2
    if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        if command -v zenity >/dev/null 2>&1; then zenity --error --title=Orpheus --text="$say" 2>/dev/null
        elif command -v kdialog >/dev/null 2>&1; then kdialog --title Orpheus --error "$say" 2>/dev/null
        elif command -v xmessage >/dev/null 2>&1; then xmessage -center "$say" 2>/dev/null
        fi
    fi
    exit 127
fi
exec "$here/p3pc-i386" "$@"
EOF
    chmod 755 "$stage/$exe_name"
  fi
fi
# --- the Linux mod tool (docs/FIRST-MOD.md): the frozen orpheus-mods of tools/p3/orpheus_mods/freeze.py, x86-64 only (the Windows one: above)
if [ -n "$tools" ]; then
  case $target in
    linux-x64)
      [ -f "$tools/orpheus-mods" ] || { echo "package.sh: no $tools/orpheus-mods (python3 tools/p3/orpheus_mods/freeze.py DIR --check)" >&2; exit 2; }
      cp "$tools/orpheus-mods" "$stage/orpheus-mods" ;;
    windows-x64) echo "package.sh: --tools is not used for windows-x64: orpheus-mods is built from this tree (--exe's folder holds its starter)" >&2 ;;
    *) echo "package.sh: --tools is for linux-x64 (the tool is an x86-64 program)" >&2; exit 2 ;;
  esac
fi
if [ -n "$symbols" ]; then
  mkdir -p "$symbols"
  bid=$(printf '%s' "$commit" | cut -c1-12)
  cp "$exe" "$symbols/$name-$bid-$exe_name"
fi

# --- the texts
cp "$repo/docs/QUICKSTART.txt" "$stage/QUICKSTART.txt"
cp "$repo/LICENSE" "$repo/NOTICE" "$repo/THIRD_PARTY.md" "$stage/"
if [ -n "$glibc" ]; then
  # one file in the repository, one glibc per Linux package: each says what it measured
  python3 - "$repo/recomplauncher.json" "$stage/recomplauncher.json" "$glibc" << 'EOF'
import json, sys
src, dst, glibc = sys.argv[1:4]
doc = json.load(open(src, encoding="utf-8"))
doc["system"]["linux"]["glibc"] = glibc
open(dst, "w", encoding="utf-8", newline="\n").write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
EOF
else
  cp "$repo/recomplauncher.json" "$stage/recomplauncher.json"
fi
cp "$repo"/LICENSES/* "$stage/LICENSES/"
cp "$repo"/third_party/licenses/* "$stage/third_party/licenses/"
cp "$repo/third_party/miniz/LICENSE" "$stage/third_party/miniz/LICENSE"
{
  printf 'Orpheus %s (%s)\n' "$version" "$target"
  printf 'built from https://github.com/Raikaru/Orpheus commit %s\n' "$commit"
  case $target in
    windows-x64) echo 'compiler: llvm-mingw x86_64-w64-mingw32 (UCRT), clang 23.1.3' ;;
    linux-i386) echo "compiler: clang 19.1.7 (Debian 13 trixie), i386; SDL3 3.4.22 and FFmpeg 7.1.6 (LGPL, built on Ubuntu 22.04) shipped beside p3pc-i386; needs a 32-bit glibc $glibc or newer" ;;
    linux-x64) echo "compiler: clang 19.1.7 (Debian 13 trixie), x86-64, position independent; SDL3 3.4.22 and FFmpeg 7.1.6 (LGPL, built on Ubuntu 22.04) shipped beside p3pc; needs glibc $glibc or newer" ;;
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
        name = os.path.basename(f)
        exe = name in ("p3pc", "p3pc-i386", "orpheus-mods") or (name.startswith("lib") and ".so" in name)
        info.external_attr = ((0o755 if exe else 0o644) | 0o100000) << 16
        with open(f, "rb") as fh:
            z.writestr(info, fh.read(), compresslevel=9)
EOF
ls -l "$out/$name.zip"
sha256sum "$out/$name.zip"
