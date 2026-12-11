#!/bin/bash
# Runs tools/p3/tests/p4update_managed_test.c (the update check under RecompLauncher: RECOMPLAUNCHER=1 starts no request, not at start, not by "check now", not by the SUPPORT toggle) on a
# build host, inside the p4pc-ci container, for Linux i386, Linux x86-64 and (under Wine) win32 and win64. Nothing is built or run on the local machine.
#
#   tools/p3/tests/p4update_managed.sh [--host <build-host>] [--targets lx,x64,w32,w64] [--neg] [--keep]
#
# p4update.c, p4update_net.c, p4cfg.c, the OS layer and the headers they include go over ssh into ~/orpheus-p4update-managed-TEST on the host (outside ~/orpheus; removed at the end unless
# --keep). Per target the line `p4update_managed_test[<target>]: rc=0: p4update_managed_test: ok (N checks)` comes back. Exit 0 = all ok.
# --neg   the negative control: the copy of p4update.c on the host loses the launcher gate of the request (`start_locked`); the test has to fail (exit 0 then means every target caught it).
set -u
HOST=${ORPHEUS_BUILD_HOST:-}
TARGETS=lx,x64,w32,w64
KEEP=0
NEG=0
while [ $# -gt 0 ]; do
  case $1 in
    --host) HOST=$2; shift 2 ;;
    --targets) TARGETS=$2; shift 2 ;;
    --keep) KEEP=1; shift ;;
    --neg) NEG=1; shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
[ -n "$HOST" ] || { echo "set ORPHEUS_BUILD_HOST or pass --host (an ssh alias of a build host)" >&2; exit 2; }
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)
DIR=orpheus-p4update-managed-$$
cd "$ROOT" || exit 2
tar cf - include/p4pc src/platform/diag/p4update.c src/platform/diag/p4update.h src/platform/diag/p4update_net.c src/platform/config/p4cfg.c src/platform/config/p4cfg.h src/platform/os tools/p3/tests/p4update_managed_test.c \
  | ssh -o BatchMode=yes "$HOST" "rm -rf ~/$DIR && mkdir -p ~/$DIR && tar xf - -C ~/$DIR" || { echo "copy to $HOST failed" >&2; exit 2; }
ssh -o BatchMode=yes "$HOST" "cat > ~/$DIR/run.sh" <<'EOS'
#!/bin/bash
# inside the container (p4pc-ci): /t is the test directory
set -u
cd /t
TARGETS=$1; NEG=$2
# a negative control: the request starts under the launcher again
if [ "$NEG" = 1 ]; then sed -i 's/if (p4update_managed() || U.checking/if (U.checking/' src/platform/diag/p4update.c; fi
rc=0
BASE="tools/p3/tests/p4update_managed_test.c src/platform/diag/p4update.c src/platform/diag/p4update_net.c src/platform/config/p4cfg.c"
for tg in ${TARGETS//,/ }; do
  case $tg in
    lx)  CC="clang --target=i386-linux-gnu -m32"; FL="-fno-pic -no-pie"; LD="-lSDL3 -lm -lpthread"; OS=src/platform/os/os_posix.c; RUN=""; EXE=a.out ;;
    x64) CC="clang --target=x86_64-linux-gnu"; FL="-fPIC"; LD="-lSDL3 -lm -lpthread"; OS=src/platform/os/os_posix.c; RUN=""; EXE=a.out ;;
    w32) CC=/opt/llvm-mingw/bin/i686-w64-mingw32-clang; FL="-mno-ms-bitfields -I/opt/p4win32/include"; LD="-L/opt/p4win32/lib -lSDL3 -lwinhttp -lshell32 -lole32"; OS=src/platform/os/os_win32.c; RUN=wine; EXE=a.exe; DLL=/opt/p4win32/bin ;;
    w64) CC=/opt/llvm-mingw/bin/x86_64-w64-mingw32-clang; FL="-mno-ms-bitfields -I/opt/p4win64/include"; LD="-L/opt/p4win64/lib -lSDL3 -lwinhttp -lshell32 -lole32"; OS=src/platform/os/os_win32.c; RUN=wine; EXE=a.exe; DLL=/opt/p4win64/bin ;;
    *) echo "unknown target $tg"; rc=2; continue ;;
  esac
  mkdir -p w-$tg && cd w-$tg
  rm -f $EXE
  CF="-O2 -g1 -Wall -Wextra -Wno-unused-parameter -D_FILE_OFFSET_BITS=64 $FL -I../include -I../src/platform"
  $CC $CF -o $EXE $(for s in $BASE $OS; do echo ../$s; done) $LD || { echo "compile failed ($tg)"; rc=1; cd ..; continue; }
  if [ -n "$RUN" ]; then
    cp $DLL/*.dll . 2>/dev/null
    export WINEPREFIX=/tmp/wp-$tg WINEDEBUG=-all WINEDLLOVERRIDES="winedbg.exe=d;mscoree,mshtml=" LANG=C.UTF-8
    [ -d $WINEPREFIX ] || timeout -s KILL 300 wineboot --init < /dev/null > /dev/null 2>&1
  fi
  out=$(timeout -s KILL 600 $RUN ./$EXE 2>&1); r=$?
  echo "p4update_managed_test[$tg]: rc=$r: $(echo "$out" | tail -6 | tr '\n' ' ')"
  if [ "$NEG" = 1 ]; then [ $r -ne 0 ] || rc=1; else [ $r -eq 0 ] || rc=1; fi
  cd ..
done
exit $rc
EOS
ssh -o BatchMode=yes "$HOST" "nice -n 19 podman run --rm --cpus=2 -v ~/$DIR:/t localhost/p4pc-ci bash /t/run.sh '${TARGETS}' '$NEG'"
rc=$?
if [ $KEEP = 0 ]; then ssh -o BatchMode=yes "$HOST" "rm -rf ~/$DIR"; fi
exit $rc
