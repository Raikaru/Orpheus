#!/bin/bash
# lbuild.sh [--head] [--rev REV] [--clean] [--x64] [-j N] [--repo DIR] [--gc] [-- NINJA-TARGETS...]
# One command: build p3pc (Windows, llvm-mingw, i386 by default) on the local machine, in a build directory of its own for your worktree, at below-normal priority,
# one build at a time across all users (a lock: you WAIT for it), ninja -j2. The local counterpart of rbuild.sh. Run it from your worktree.
#   --head      build the committed tree (HEAD or --rev), not the working tree: other uncommitted edits stay out (the tree is staged in <local>/src/<key>,
#               only changed files rewritten, so the build stays incremental)
#   --clean     rebuild from scratch (deletes your build directory first; a cold build is mostly cache hits when anyone built the same sources before, see below)
#   --x64       the 64-bit guest-memory build (x86_64-w64-mingw32, docs/p3/WINDOWS.md "x64"); default: the 32-bit build
#   -j N        fewer than 2 jobs (2 is the most and the default)
#   --repo DIR  the checkout (default: $ORPHEUS_REPO, else the git checkout of the current directory, else the main checkout)
#   --gc        delete the build directories of worktrees that no longer exist, then exit
#   -- ...      ninja targets instead of `p3pc p4_dlls`
# Result: <local>/out/<key>/win32|win64/p3pc-<sha12>.exe + the DLLs it needs + p3pc.info (what it was built from) + p3pc.latest (the name lrun.sh runs),
# log <local>/out/<key>/lbuild.log. Exit code = the build's. <key> = <worktree name>-<6 hex of its path>.
# One compiler cache for every worktree (ccache, <ccache>; objects are hard links to its entries: no second copy): a compile whose sources, flags and compiler are the same as
# an earlier build's, by any worktree, is not run again. For that every compile sees the same paths whatever the worktree is called: lcc.py (the compiler launcher) and
# tools/ee_float_cc.py replace your tree and build directory by <local>/cc/src and cc/build (junctions that point at yours while you hold the build lock) in the compile command
# only; CMake, ninja and the generator scripts keep the real paths. LBUILD_NOCACHE=1 builds without ccache (the canonical paths stay, so the executable is the same bytes).
# Env: ORPHEUS_REPO, ORPHEUS_LOCAL (<local>), LBUILD_NOCACHE, P3W_CCACHE_EXE (<toolchains>/ccache/ccache.exe), P3W_CCACHE_DIR (<ccache>). Details: docs/p3/LOCAL-RUN.md.
set -euo pipefail
LIB_NAME=lbuild.sh
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$HERE/llib.sh"

REPO_ARG=; HEAD=0; REV=HEAD; CLEAN=0; X64=0; JOBS=2; GC=0; TARGETS=()
while [ $# -gt 0 ]; do
  case $1 in
    --head) HEAD=1 ;;
    --rev) REV=$2; HEAD=1; shift ;;
    --clean) CLEAN=1 ;;
    --x64) X64=1 ;;
    -j) JOBS=$2; shift ;;
    --repo) REPO_ARG=$2; shift ;;
    --gc) GC=1 ;;
    --) shift; TARGETS=("$@"); break ;;
    -h|--help) sed -n 2,19p "$0"; exit 0 ;;
    *) llib_die "unknown argument $1" ;;
  esac
  shift
done
case $JOBS in ''|*[!0-9]*|0) llib_die "-j wants 1 or 2" ;; esac
[ "$JOBS" -le 2 ] || { echo "lbuild.sh: -j is capped at 2"; JOBS=2; }

CCACHE_EXE=${P3W_CCACHE_EXE:-$ORPHEUS_WORK/toolchains/ccache/ccache.exe}
CCACHE_ROOT=${P3W_CCACHE_DIR:-$ORPHEUS_WORK/ccache}
CANON=$LROOT/cc                     # the junctions cc/src and cc/build (see the header)
CSRC=$(cygpath -m "$CANON/src")     # <local>/cc/src
CBUILD=$(cygpath -m "$CANON/build") # <local>/cc/build

if [ $GC = 1 ]; then
  # A build directory belongs to a worktree: build/<key>-win32|win64 names it in lbuild.tree (repo=), else in p3pc.info of its last result, else (a --head build of an older lbuild.sh)
  # in the CMake cache. Its tree is gone when no CMakeLists.txt is there. The staged tree of a key without a build directory left goes with it.
  for d in "$LROOT"/build/*-win32 "$LROOT"/build/*-win64; do
    [ -d "$d" ] || continue
    b=$(basename "$d"); key=${b%-win*}; arch=${b##*-}
    repo=$(sed -n 's/^repo=//p' "$d/lbuild.tree" 2>/dev/null | head -1 || true)
    [ -n "$repo" ] || repo=$(sed -n 's/^repo=//p' "$LROOT/out/$key/$arch/p3pc.info" 2>/dev/null | head -1 || true)
    [ -n "$repo" ] || repo=$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$d/CMakeCache.txt" 2>/dev/null | head -1 || true)
    if [ -n "$repo" ] && [ ! -f "$repo/CMakeLists.txt" ]; then
      echo "lbuild.sh: removing $d ($(du -sm "$d" 2>/dev/null | cut -f1) MB; its worktree $repo is gone)"
      rm -rf "$d"
      if ! ls -d "$LROOT/build/$key"-win* >/dev/null 2>&1 && [ -d "$LROOT/src/$key" ]; then echo "lbuild.sh: removing $LROOT/src/$key (the staged tree of $key)"; rm -rf "$LROOT/src/$key"; fi
    fi
  done
  exit 0
fi

llib_repo "$REPO_ARG"
ARCH=win32; [ $X64 = 1 ] && ARCH=win64
BUILD=$LROOT/build/$KEY-$ARCH
OUT=$LROOT/out/$KEY
if [ $HEAD = 1 ]; then SRC=$LROOT/src/$KEY; else SRC=$REPO; fi   # the tree that is compiled
mkdir -p "$OUT" "$LROOT/build" "$LROOT/src"
# the log shows your own paths where the compiler says the canonical ones: an error line points at a file you can open
esc() { printf '%s' "$1" | sed -e 's/[\\&|]/\\&/g'; }
SRC_M=$(cygpath -m "$SRC"); BUILD_M=$(cygpath -m "$BUILD"); SRC_W=$(cygpath -w "$SRC"); BUILD_W=$(cygpath -w "$BUILD")
exec > >(sed -u -e "s|$(esc "$CSRC")|$(esc "$SRC_M")|g" -e "s|$(esc "$CBUILD")|$(esc "$BUILD_M")|g" \
                -e "s|$(esc "$(cygpath -w "$CANON/src")")|$(esc "$SRC_W")|g" -e "s|$(esc "$(cygpath -w "$CANON/build")")|$(esc "$BUILD_W")|g" | tee "$OUT/lbuild.log") 2>&1

llib_lower_priority
SHORT=$(git -C "$REPO" rev-parse --short "$REV")
if [ $HEAD = 1 ]; then SRC_INFO="commit $SHORT"
else SRC_INFO="working tree on $(git -C "$REPO" rev-parse --short HEAD)$([ -n "$(git -C "$REPO" status --porcelain --untracked-files=no | head -1)" ] && echo ' + local changes' || true)"; fi
USE_CACHE=1
if [ "${LBUILD_NOCACHE:-0}" = 1 ]; then USE_CACHE=0
elif [ ! -f "$CCACHE_EXE" ]; then USE_CACHE=0; echo "lbuild.sh: warning: no ccache at $CCACHE_EXE: building without the compiler cache"; fi
echo "lbuild.sh: $KEY ($ARCH): $SRC_INFO; build directory $BUILD; priority below normal; compiler cache $([ $USE_CACHE = 1 ] && echo "on ($CCACHE_ROOT)" || echo off)"

T0=$(llib_now)
llib_wait_lock "the build lock" "$LOCKS/build" "$KEY $ARCH"
trap 'llib_lock_release "$LOCKS/build"' EXIT
T1=$(llib_now)

if [ $HEAD = 1 ]; then
  python "$HERE/lsync.py" --repo "$REPO" --rev "$REV" --dest "$SRC"
fi
[ -f "$SRC/tools/p3/win/build.sh" ] || llib_die "$SRC has no tools/p3/win/build.sh (the Windows build scripts: merge origin/main)"

# the toolchain (the same pins as docs/p3/WINDOWS.md; override any of them in the environment)
export P3W_TOOLS=${P3W_TOOLS:-$ORPHEUS_WORK/toolchains}
export P4PC_LLVM_MINGW=${P4PC_LLVM_MINGW:-$ORPHEUS_WORK/toolchains/llvm-mingw-20261006-ucrt-x86_64}
export P4_WIN32_PREFIX=${P4_WIN32_PREFIX:-$ORPHEUS_WORK/toolchains/p4win32}
export P4_WIN64_PREFIX=${P4_WIN64_PREFIX:-$ORPHEUS_WORK/toolchains/p4win64}
export P3_P4RW_DECOMP=${P3_P4RW_DECOMP:-$ORPHEUS_WORK/p4pin} P3_P4RW_IZANAGI=${P3_P4RW_IZANAGI:-$ORPHEUS_WORK/izref}
export P3W_BUILD=$BUILD PYTHONUTF8=1 PYTHONIOENCODING=utf-8
# __DATE__/__TIME__ in the RenderWare headers: one fixed date, so that the same sources make the same objects on any day (ccache then hashes the value, not the day)
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-0}
# The Izanagi RenderWare clean layer at the pin of the tree being built (config/rwclean_pin.txt, docs/p3/RWCLEAN.md): $P3W_TOOLS/izrwc-<commit10>, made once by `git archive` of
# the commit out of $IZRWC_REPO (the checkout that has it; default <izanagi-rwclean>), so that a pin moved on main needs nothing from anyone. A build directory made for another pin
# gets its P3_RWCLEAN_IZANAGI re-pointed. P3_RWCLEAN_IZANAGI in the environment wins (and is not touched).
PIN=$(awk '$1 == "commit" { print $2; exit }' "$SRC/config/rwclean_pin.txt" 2>/dev/null || true)
if [ -n "$PIN" ] && [ -z "${P3_RWCLEAN_IZANAGI:-}" ]; then
  RWC_REPO=${IZRWC_REPO:-}
  RWC_DIR=$P3W_TOOLS/izrwc-${PIN:0:10}
  if [ ! -f "$RWC_DIR/src/rwclean/rwc.h" ]; then
    echo "lbuild.sh: extracting the RenderWare clean layer pin ${PIN:0:10} from $RWC_REPO into $RWC_DIR"
    rm -rf "$RWC_DIR.tmp"; mkdir -p "$RWC_DIR.tmp"
    if git -C "$RWC_REPO" archive "$PIN" src/rwclean tools/rw_clean_bind.py config/rw_clean.json | tar -x -C "$RWC_DIR.tmp"; then
      rm -rf "$RWC_DIR"; mv "$RWC_DIR.tmp" "$RWC_DIR"
    else
      rm -rf "$RWC_DIR.tmp"; RWC_DIR=
      echo "lbuild.sh: cannot extract pin $PIN from IZRWC_REPO=$RWC_REPO: the layer stays off or the configure says why"
    fi
  fi
  if [ -n "$RWC_DIR" ] && [ -f "$RWC_DIR/src/rwclean/rwc.h" ]; then
    export P3_RWCLEAN_IZANAGI=$RWC_DIR
    HAVE_RWC=$(sed -n 's/^P3_RWCLEAN_IZANAGI:PATH=//p' "$BUILD/CMakeCache.txt" 2>/dev/null | head -1) || HAVE_RWC=   # (a fresh build directory has no cache: under set -e that exited silently)
    if [ -f "$BUILD/CMakeCache.txt" ] && [ "$HAVE_RWC" != "$RWC_DIR" ]; then
      echo "lbuild.sh: the build directory's layer checkout was $HAVE_RWC: now $RWC_DIR"
      cmake -DP3_RWCLEAN_IZANAGI="$RWC_DIR" "$BUILD" >/dev/null 2>&1 || true
    fi
  fi
fi
[ $CLEAN = 1 ] && rm -rf "$BUILD"
# a staged (--head) or moved tree: a build directory made for another source directory is remade
want=$(cd "$SRC" && { pwd -W 2>/dev/null || pwd; })
if [ -f "$BUILD/CMakeCache.txt" ]; then
  have=$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$BUILD/CMakeCache.txt" | head -1)
  if [ "${have,,}" != "${want,,}" ]; then echo "lbuild.sh: the build directory was made for $have, not $want: starting it over"; rm -rf "$BUILD"; fi
fi
mkdir -p "$BUILD"
printf 'repo=%s\ntree=%s\n' "$REPO" "$want" > "$BUILD/lbuild.tree"   # (which worktree the directory belongs to: --gc)

# The canonical paths: junctions (the build lock is held, so nobody else compiles through them) to this build's tree and build directory. lcc.py and ee_float_cc.py rewrite the compile
# commands from the real paths to these, so the compiler and ccache see <local>/cc/src and cc/build whichever worktree it is. (Only compiles: Python resolves a junction to its target,
# so CMake, ninja and the generator scripts must keep the real paths.)
lb_junction() {   # LINK TARGET: LINK (a junction or absent) becomes a junction to TARGET
  local wl wt; wl=$(cygpath -w "$1"); wt=$(cygpath -w "$2")
  cmd //c rmdir "$wl" >/dev/null 2>&1 || true   # rmdir removes a junction (a dangling one too), never what it points at, and refuses a real directory with files
  [ ! -e "$1" ] || llib_die "$wl is a real directory, not a junction: remove it"
  cmd //c mklink //J "$wl" "$wt" >/dev/null || llib_die "cannot make the junction $wl -> $wt"
}
mkdir -p "$CANON"
lb_junction "$CANON/src" "$SRC"
lb_junction "$CANON/build" "$BUILD"
[ -f "$CANON/src/tools/p3/win/build.sh" ] || llib_die "the junction $CSRC does not lead to $SRC"
export P3W_CC_MAP="$want=$CSRC|$(cygpath -m "$BUILD")=$CBUILD" P3W_CC_CWD=$CBUILD

# The compiler cache: ccache (<toolchains>/ccache), one directory for every worktree, objects hard-linked from it (hard_link needs compression off). The policy is in the environment
# so that no stray ccache.conf changes it (no base_dir: the canonical paths make every worktree's compiles alike). P3W_CCACHE makes tools/ee_float_cc.py (the launcher of the decomp
# mirror) cache its whole compile as one entry. ccache is not put on PATH: an older ee_float_cc.py would find it there and cache the front end alone, rewriting the hard-linked file.
LCC=$(cygpath -m "$HERE/lcc.py")
PYEXE=${P3W_LCC_PYTHON:-}   # a real python for the launcher (not the Store alias or MSYS's: slower to start)
if [ -z "$PYEXE" ]; then for p in $(type -ap python.exe); do case $p in */WindowsApps/*|/c/msys64/*|/mingw*|/usr/*) ;; *) PYEXE=$p; break ;; esac; done; fi
PYEXE=$(cygpath -m "${PYEXE:-${P4_PYTHON:-$(command -v python.exe || command -v python)}}")
LAUNCHER="$PYEXE;$LCC"
if [ $USE_CACHE = 1 ]; then
  mkdir -p "$CCACHE_ROOT"
  export CCACHE_DIR=$CCACHE_ROOT CCACHE_CONFIGPATH=$CCACHE_ROOT/ccache.conf CCACHE_HARDLINK=1 CCACHE_NOCOMPRESS=1 CCACHE_MAXSIZE=6G P3W_CCACHE=$CCACHE_EXE
  unset CCACHE_BASEDIR CCACHE_SLOPPINESS CCACHE_DISABLE CCACHE_PREFIX CCACHE_NAMESPACE CCACHE_EXTRAFILES CCACHE_RECACHE CCACHE_READONLY || true
  [ -f "$CCACHE_CONFIGPATH" ] || "$CCACHE_EXE" -o max_size=6G -o hard_link=true -o compression=false >/dev/null 2>&1 || true   # (for `ccache -s` by hand; the environment decides here)
  LAUNCHER="$LAUNCHER;$(cygpath -m "$CCACHE_EXE")"
else
  unset P3W_CCACHE || true
fi
case $LAUNCHER in *" "*) echo "lbuild.sh: a blank in the python or launcher path ($LAUNCHER): no compiler launcher"; LAUNCHER= ;; esac
# (CMake has no launcher for the assembler: the one assembled file, win32_ps2ram.S, is compiled as it was, with its debug directory named canonically by a flag)
LAUNCH_ARGS=(-DCMAKE_C_COMPILER_LAUNCHER="$LAUNCHER" -DCMAKE_CXX_COMPILER_LAUNCHER="$LAUNCHER" -DCMAKE_ASM_FLAGS="-fdebug-prefix-map=$want=$CSRC")
export P3W_CMAKE_ARGS="${P3W_CMAKE_ARGS:-} ${LAUNCH_ARGS[*]}"     # (the first configure of a build directory; build.sh splits it at blanks)
if [ -f "$BUILD/CMakeCache.txt" ]; then
  have=$(sed -n 's/^CMAKE_C_COMPILER_LAUNCHER:[A-Z]*=//p' "$BUILD/CMakeCache.txt" | head -1)
  have_asm=$(sed -n 's/^CMAKE_ASM_FLAGS:STRING=//p' "$BUILD/CMakeCache.txt" | head -1)
  if [ "${have,,}" != "${LAUNCHER,,}" ] || [ "$have_asm" != "-fdebug-prefix-map=$want=$CSRC" ]; then
    echo "lbuild.sh: the build directory's compiler launcher / assembler flags changed (was '$have'): now '$LAUNCHER' (what they touch is compiled once more)"
    cmake "${LAUNCH_ARGS[@]}" "$BUILD" >/dev/null 2>&1 || true
  fi
fi

BARGS=(); [ $X64 = 1 ] && BARGS+=(--x64)
[ ${#TARGETS[@]} -gt 0 ] || TARGETS=(p3pc p4_dlls)
ccache_stats() { [ $USE_CACHE = 1 ] && "$CCACHE_EXE" --print-stats 2>/dev/null || true; }
STATS0=$(ccache_stats)
set +e
bash "$SRC/tools/p3/win/build.sh" ${BARGS[@]+"${BARGS[@]}"} -j"$JOBS" "${TARGETS[@]}"   # (build.sh passes -j2 first: the last -j wins)
RC=$?
set -e
T2=$(llib_now)
if [ $USE_CACHE = 1 ]; then   # what the cache did in this build (the build lock means nobody else was compiling): hits / misses / compiles it could not cache
  { printf '%s\n' "$STATS0"; echo '--'; ccache_stats; } | awk -F'\t' '
    /^--$/ { second = 1; next }
    NF == 2 { if (second) b[$1] = $2; else a[$1] = $2 }
    END { for (k in b) d[k] = b[k] - a[k]
          hit = d["direct_cache_hit"] + d["preprocessed_cache_hit"]; miss = d["cache_miss"]; other = 0
          for (k in d) if (k ~ /^(bad_|could_not|unsupported_|compile_failed|called_for_|preprocessor_error|multiple_source|no_input|output_to_stdout|autoconf|compiler_)/ || k == "disabled" || k == "internal_error") other += d[k]
          printf "lbuild.sh: compiler cache in this build: %d hits (%d direct, %d preprocessed), %d misses, %d not cacheable", hit, d["direct_cache_hit"], d["preprocessed_cache_hit"], miss, other
          if (hit + miss > 0) printf " (hit rate %.1f%% of %d cacheable)", 100 * hit / (hit + miss), hit + miss
          printf "\n" }'
  echo "lbuild.sh: compiler cache now: $("$CCACHE_EXE" --show-stats 2>/dev/null | awk '/Cache size/ { sub(/^ +/, ""); print }' | head -1)"
fi
if [ $RC -ne 0 ]; then echo "lbuild.sh: build failed (rc=$RC); wait $(llib_el "$T0" "$T1")s build $(llib_el "$T1" "$T2")s"; exit $RC; fi

if [ ! -f "$BUILD/p3pc.exe" ]; then echo "lbuild.sh: no p3pc.exe in the build directory (the targets did not include it): nothing to publish"; exit 0; fi
# publish: the exe under a name of its content (a running game keeps its file), the DLLs beside it, the two newest exes kept
DEST=$OUT/$ARCH
mkdir -p "$DEST"
SHA=$(sha256sum "$BUILD/p3pc.exe" | cut -c1-12)
NAME=p3pc-$SHA.exe
if [ ! -f "$DEST/$NAME" ]; then cp "$BUILD/p3pc.exe" "$DEST/$NAME.part" && mv -f "$DEST/$NAME.part" "$DEST/$NAME"; fi
for dll in "$BUILD"/*.dll; do
  [ -f "$dll" ] || continue
  b=$(basename "$dll"); cmp -s "$dll" "$DEST/$b" 2>/dev/null || cp "$dll" "$DEST/$b" 2>/dev/null || echo "lbuild.sh: $b is in use, kept the old copy"
done
echo "$NAME" > "$DEST/p3pc.latest"
{ echo "exe=$NAME"; echo "key=$KEY"; echo "arch=$ARCH"; echo "source=$SRC_INFO"; echo "repo=$REPO"; echo "built=$(date '+%Y-%m-%d %H:%M:%S')"; } > "$DEST/p3pc.info"
ls -t "$DEST"/p3pc-*.exe | tail -n +3 | xargs -r rm -f 2>/dev/null || true   # the two newest are kept (the disk is shared)
echo "lbuild.sh: $SRC_INFO -> $DEST/$NAME ($(stat -c %s "$DEST/$NAME") bytes)  wait $(llib_el "$T0" "$T1")s  build $(llib_el "$T1" "$T2")s"
