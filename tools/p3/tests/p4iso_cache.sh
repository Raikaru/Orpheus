#!/bin/bash
# Runs tools/p3/tests/p4iso_cache_test.c (the boot executable's copy of src/platform/config/p4elf_cache.c: keyed by SHA-256, not by size) on a build host, inside the
# p4pc-ci container, for Linux i386, Linux x86-64 and (under Wine) win32 and win64. Nothing is built or run on the local machine.
#
#   tools/p3/tests/p4iso_cache.sh [--host <build-host>] [--targets lx,x64,w32,w64] [--neg] [--keep] [--iso HOSTPATH]
#
# The test, p4elf_cache.c, iso9660.c, content_digest.c and the headers they include go over ssh into ~/orpheus-p4iso-cache-TEST on the host (outside ~/orpheus; removed at
# the end unless --keep). Per target the line `p4iso_cache_test[<target>]: rc=0: p4iso_cache_test: ok (N checks)` comes back. Exit 0 = all ok.
# --iso HOSTPATH  also runs the test against a real disc image on the host (read-only; e.g. a path under the host's ISO folder): the executable of that disc into a copy, again (kept), with
#         one bit of the copy flipped (rewritten); it prints the executable's SHA-256 to compare with `sha256sum` of the file cut out of the image. Linux targets only (lx, x64).
# --neg   the negative control: the copy of p4elf_cache.c on the host keys the copy by its size again (`copy_matches` stops comparing the digest); the test has to fail
#         (exit 0 then means every target caught it).
set -u
HOST=${ORPHEUS_BUILD_HOST:-}
TARGETS=lx,x64,w32,w64
KEEP=0
NEG=0
ISO=
while [ $# -gt 0 ]; do
  case $1 in
    --host) HOST=$2; shift 2 ;;
    --targets) TARGETS=$2; shift 2 ;;
    --keep) KEEP=1; shift ;;
    --neg) NEG=1; shift ;;
    --iso) ISO=$2; shift 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
[ -n "$HOST" ] || { echo "set ORPHEUS_BUILD_HOST or pass --host (an ssh alias of a build host)" >&2; exit 2; }
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)
DIR=orpheus-p4iso-cache-$$
cd "$ROOT" || exit 2
tar cf - include/p4pc src/platform/config/p4elf_cache.c src/platform/config/p4elf_cache.h src/platform/files/iso9660.c engine/src/platform/files/iso9660.h engine/src/platform/content_digest.c tools/p3/tests/p4iso_cache_test.c \
  | ssh -o BatchMode=yes "$HOST" "rm -rf ~/$DIR && mkdir -p ~/$DIR && tar xf - -C ~/$DIR" || { echo "copy to $HOST failed" >&2; exit 2; }
ssh -o BatchMode=yes "$HOST" "cat > ~/$DIR/run.sh" <<'EOS'
#!/bin/bash
# inside the container (p4pc-ci): /t is the test directory
set -u
cd /t
TARGETS=$1; NEG=$2; ISO=${3:-}
# a negative control: a copy that is "the disc's" whenever it has the disc's size (the old key)
if [ "$NEG" = 1 ]; then sed -i 's/return strcmp(have, digest) == 0;/return 1;/' src/platform/config/p4elf_cache.c; fi
rc=0
SRC="tools/p3/tests/p4iso_cache_test.c src/platform/config/p4elf_cache.c src/platform/files/iso9660.c engine/src/platform/content_digest.c"
for tg in ${TARGETS//,/ }; do
  case $tg in
    lx)  CC="clang --target=i386-linux-gnu -m32"; FL="-fno-pic -no-pie"; RUN=""; EXE=a.out ;;   # non-PIC code needs a non-PIE link: a PIE's PLT stubs expect %ebx = the GOT
    x64) CC="clang --target=x86_64-linux-gnu"; FL="-fPIC"; RUN=""; EXE=a.out ;;
    w32) CC=/opt/llvm-mingw/bin/i686-w64-mingw32-clang; FL="-mno-ms-bitfields"; RUN=wine; EXE=a.exe ;;
    w64) CC=/opt/llvm-mingw/bin/x86_64-w64-mingw32-clang; FL="-mno-ms-bitfields"; RUN=wine; EXE=a.exe ;;
    *) echo "unknown target $tg"; rc=2; continue ;;
  esac
  mkdir -p w-$tg && cd w-$tg
  rm -f $EXE
  CF="-O2 -g1 -Wall -Wextra -D_FILE_OFFSET_BITS=64 $FL -I../include -I../src/platform/config -I../src/platform/files"
  $CC $CF -o $EXE $(for s in $SRC; do echo ../$s; done) || { echo "compile failed ($tg)"; rc=1; cd ..; continue; }
  if [ -n "$RUN" ]; then
    export WINEPREFIX=/tmp/wp-$tg WINEDEBUG=-all WINEDLLOVERRIDES="winedbg.exe=d;mscoree,mshtml=" LANG=C.UTF-8
    [ -d $WINEPREFIX ] || timeout -s KILL 300 wineboot --init < /dev/null > /dev/null 2>&1
  fi
  out=$(timeout -s KILL 600 $RUN ./$EXE 2>&1); r=$?
  echo "p4iso_cache_test[$tg]: rc=$r: $(echo "$out" | tail -6 | tr '\n' ' ')"
  if [ "$NEG" = 1 ]; then [ $r -ne 0 ] || rc=1; else [ $r -eq 0 ] || rc=1; fi
  if [ -n "$ISO" ] && [ -z "$RUN" ]; then
    out=$(timeout -s KILL 600 ./$EXE "$ISO" 2>&1); r=$?
    echo "p4iso_cache_test[$tg, real disc]: rc=$r"; echo "$out" | sed 's/^/    /'
    [ $r -eq 0 ] || rc=1
  fi
  cd ..
done
exit $rc
EOS
ISOMOUNT=; [ -n "$ISO" ] && ISOMOUNT="-v $ISO:/disc.iso:ro"
ssh -o BatchMode=yes "$HOST" "nice -n 19 podman run --rm --cpus=2 -v ~/$DIR:/t $ISOMOUNT localhost/p4pc-ci bash /t/run.sh '${TARGETS}' '$NEG' '${ISO:+/disc.iso}'"
rc=$?
if [ $KEEP = 0 ]; then ssh -o BatchMode=yes "$HOST" "rm -rf ~/$DIR"; fi
exit $rc
