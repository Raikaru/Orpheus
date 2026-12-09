#!/bin/bash
# Configure and build p3pc.exe (Windows, llvm-mingw) from Git Bash or MSYS2. docs/p3/WINDOWS.md says what to install first.
#
#   tools/p3/win/build.sh [--clean] [--x64] [ninja args]    default target: p3pc and the DLLs beside it
#
# --x64 builds the 64-bit guest-memory model (x86_64-w64-mingw32, docs/p3/WINDOWS.md "x64": it links and starts, it does not play yet) in its own
# build directory; --clean (first) deletes the build directory.
#
# Environment (each has a default under $P3W_TOOLS, which defaults to $HOME/p3win-tools):
#   P4PC_LLVM_MINGW      the llvm-mingw directory (tools/p3/win/setup.sh puts it in $P3W_TOOLS/llvm-mingw)
#   P4_WIN32_PREFIX      SDL3 and FFmpeg for i686-w64-mingw32 (ci/win32/build_deps.sh output; $P3W_TOOLS/p4win32)
#   P4_WIN64_PREFIX      the same for x86_64-w64-mingw32 ($P3W_TOOLS/p4win64; setup.sh --x64)
#   P3_P4RW_DECOMP       the Persona 4 decomp at Izanagi's pin (18016afe), read-only ($P3W_TOOLS/p4pin)
#   P3_P4RW_IZANAGI      an Izanagi checkout (eedf6b8f), read-only ($P3W_TOOLS/izanagi)
#   P3_RWCLEAN_IZANAGI   an Izanagi checkout at config/rwclean_pin.txt ($P3W_TOOLS/izrwc, setup.sh --izrwc): with it the clean layer's math is built (P3_RW_CLEAN, default on)
#   P3W_CMAKE_ARGS       more cmake arguments for the first configure of a build directory, e.g. "-DP3_RW_CLEAN=math -DP3_RWCLEAN_IZANAGI=<Izanagi checkout at config/rwclean_pin.txt>"
#                        (docs/p3/RWCLEAN.md)
#   P3W_BUILD            the build directory (<repo>/../orpheus-win-build, with --x64 <repo>/../orpheus-win64-build)
#   P4_PYTHON            a real python.exe (the Store alias and extensionless shell wrappers cannot be launched by CMake)
# At most two compiles run at once (-j2; the 64-bit mirror's rewrites also use two jobs).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && { pwd -W 2>/dev/null || pwd; })
tools=${P3W_TOOLS:-$HOME/p3win-tools}
export P4PC_LLVM_MINGW=${P4PC_LLVM_MINGW:-$tools/llvm-mingw}
# The python tools read the decomp's UTF-8 text: the Windows default codepage (cp1252) cannot decode it.
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

clean=0
x64=0
while [ $# -gt 0 ]; do
  case $1 in --clean) clean=1; shift ;; --x64) x64=1; shift ;; *) break ;; esac
done
prefix=${P4_WIN32_PREFIX:-$tools/p4win32}
toolchain=toolchain-win32.cmake
buildname=orpheus-win-build
prefix_arg="-DP4_WIN32_PREFIX=$prefix"
if [ $x64 = 1 ]; then
  prefix=${P4_WIN64_PREFIX:-$tools/p4win64}
  toolchain=toolchain-win64.cmake
  buildname=orpheus-win64-build
  prefix_arg="-DP4_WIN64_PREFIX=$prefix"
fi
decomp=${P3_P4RW_DECOMP:-$tools/p4pin}
izanagi=${P3_P4RW_IZANAGI:-$tools/izanagi}
# the Izanagi RenderWare clean layer at config/rwclean_pin.txt (docs/p3/RWCLEAN.md): used when the checkout is there ($tools/izrwc, setup.sh --izrwc), else the library's math stays
izrwc=${P3_RWCLEAN_IZANAGI:-$tools/izrwc}
rwc_arg=; [ -f "$izrwc/src/rwclean/rwc.h" ] && rwc_arg="-DP3_RWCLEAN_IZANAGI=$izrwc"
build=${P3W_BUILD:-$root/../$buildname}

[ $clean = 1 ] && rm -rf "$build"
for d in "$P4PC_LLVM_MINGW/bin" "$prefix/lib" "$decomp/src" "$izanagi/tools"; do
  [ -e "$d" ] || { echo "build.sh: $d is missing: see docs/p3/WINDOWS.md" >&2; exit 2; }
done
python=${P4_PYTHON:-$(command -v python.exe || command -v python)}
ninja=$(command -v ninja || echo C:/msys64/mingw64/bin/ninja.exe)
if [ ! -f "$build/build.ninja" ]; then
  cmake -S "$root" -B "$build" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$root/cmake/$toolchain" \
    -DCMAKE_MAKE_PROGRAM="$ninja" -DP4_PYTHON="$python" "$prefix_arg" \
    -DP3_P4RW_DECOMP="$decomp" -DP3_P4RW_IZANAGI="$izanagi" $rwc_arg ${P3W_CMAKE_ARGS:-}
fi
[ $# -gt 0 ] || set -- p3pc p4_dlls
exec "$ninja" -C "$build" -j2 "$@"
