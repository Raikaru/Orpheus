#!/bin/sh
# Runs INSIDE the p4pc-ci container (started by rrun-remote.sh when the binary is a Windows exe: rrun.sh --win64 / --win32): p3pc.exe under Wine 10, headless on an Xvfb of its own.
#   usage: rrun-wine.sh TAG SECS EXE            (EXE = /orpheus/bin/p3pc-<sha12>.exe; the run directory /orpheus/run/TAG is the working directory)
# The game's GL comes from Mesa llvmpipe through Wine's winex11 (GLX); Wine's WGL has no OpenGL ES profile, so rrun.sh sets P4PC_GL_API=gl (desktop 3.3 core: the same game, another renderer
# back end). The wine prefix, a copy of the exe and the SDL3 / FFmpeg DLLs of the image (/opt/p4win64 or /opt/p4win32, by the exe's machine type) live in /orpheus/wine/TAG and are removed at the end.
# SECS limits the game only (not the 7-10 s of the prefix's creation); the exit code (137 = killed at the limit) is written to /orpheus/run/TAG/rc by the caller.
TAG=$1; SECS=$2; EXE=$3
R=/orpheus/run/$TAG
W=/orpheus/wine/$TAG
rm -rf "$W"; mkdir -p "$W"
cp "$EXE" "$W/p3pc.exe" || exit 5
# the machine type of the PE header: 0x8664 = x86_64, 0x014c = i386
MACH=$(python3 -c '
import struct,sys
d=open(sys.argv[1],"rb").read(4096)
o=struct.unpack_from("<I",d,0x3c)[0]
print(hex(struct.unpack_from("<H",d,o+4)[0]))' "$W/p3pc.exe")
case $MACH in
  0x8664) PFX=/opt/p4win64 ;;
  0x14c)  PFX=/opt/p4win32 ;;
  *) echo "rrun-wine: $EXE is not an i386 / x86_64 PE ($MACH)"; exit 5 ;;
esac
cp "$PFX"/bin/*.dll "$W/"
export WINEPREFIX=$W/prefix WINEDEBUG=${WINEDEBUG:--all} WINEDLLOVERRIDES="winedbg.exe=d;mscoree,mshtml=" LANG=C.UTF-8 LC_ALL=C.UTF-8
mkdir -p "$WINEPREFIX"
Xvfb :99 -screen 0 1024x768x24 +extension GLX -nolisten tcp > "$W/xvfb.log" 2>&1 &
XVFB=$!
export DISPLAY=:99
n=0; while [ ! -S /tmp/.X11-unix/X99 ] && [ $n -lt 50 ]; do sleep 0.2; n=$((n + 1)); done
t0=$(date +%s)
timeout -s KILL 300 wineboot --init < /dev/null > "$W/wineboot.log" 2>&1 || { echo "rrun-wine: wineboot failed"; cat "$W/wineboot.log"; }
echo "rrun-wine: wine prefix ready in $(( $(date +%s) - t0 )) s; $(wine --version), $MACH, $PFX"
cd "$R" || exit 5
timeout -s KILL "$SECS" wine "$W/p3pc.exe"
RC=$?
wineserver -k > /dev/null 2>&1
kill "$XVFB" > /dev/null 2>&1
rm -rf "$W"
exit $RC
