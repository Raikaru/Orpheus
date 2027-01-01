#!/bin/bash
# The Windows orpheus-mods as a package holds it (tools/p3/orpheus_mods/win_tool.py: our starter, CPython's embeddable package, the tool's
# sources), under Wine: the tool's golden cases and every example of the player pages through it, then what only the packaged program has
# to get right (paths with spaces and non-ASCII letters, a deep folder, the player's Python settings, arguments, a missing folder); before
# that, win_tool.py's own checks (tools/p3/tests/orpheus_mods/win_tool_test.py).
#   bash tools/p3/tests/orpheus_mods_packed.sh BUILD_DIR OUT_DIR
# BUILD_DIR: a windows-x64 build (it holds orpheus-mods.exe). OUT_DIR: a new folder; nothing is deleted. Run from the repository root in the
# build image (Wine; the embeddable package is $P4PC_PYTHON_EMBED or is downloaded). Exit 0 = all of it.
set -u
build=${1:?build dir} out=${2:?out dir}
[ ! -e "$out/tool" ] || { echo "orpheus_mods_packed: $out/tool exists: give a new OUT_DIR" >&2; exit 2; }
repo=$(pwd)
mkdir -p "$out" && out=$(cd "$out" && pwd)
export WINEDEBUG=${WINEDEBUG:--all} WINEDLLOVERRIDES=${WINEDLLOVERRIDES:-winedbg.exe=d;mscoree,mshtml=} LANG=C.UTF-8
export WINEPREFIX=${WINEPREFIX:-$out/wine} PYTHONDONTWRITEBYTECODE=1
# Wine prints "error: XDG_RUNTIME_DIR is invalid or not set in the environment." into the tool's output in a container without one, and the
# golden cases compare that output byte for byte (as in orpheus_mods.sh)
if [ -z "${XDG_RUNTIME_DIR:-}" ]; then export XDG_RUNTIME_DIR="$out/xdg"; mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"; fi
[ -d "$WINEPREFIX" ] || timeout -s KILL 300 wineboot --init < /dev/null > /dev/null 2>&1
python3 tools/p3/tests/orpheus_mods/win_tool_test.py --work "$out/win_tool_test" || exit 1
wineline=$repo/tools/p3/tests/orpheus_mods/wine_line.py   # the three lines of Wine's own that do not count, and why
python3 "$wineline" || exit 1
tool=$out/tool
cache=${P4PC_DL_CACHE:-$out/dl}
python3 tools/p3/orpheus_mods/win_tool.py "$tool" --starter "$build/orpheus-mods.exe" --cache "$cache" || exit 1
run=$out/orpheus-mods
printf '#!/bin/sh\nexec wine "%s/orpheus-mods.exe" "$@"\n' "$tool" > "$run"
chmod +x "$run"
rc=0
# python.org's own python.exe of the same package, run on this source tree: the reference of the checks below, and the Python on the PATH that
# `{python}` of --game-planner names (two golden cases; a player's released program has no Python of its own for that either)
src=$repo/tools/p3/orpheus_mods
python3 -m zipfile -e "${P4PC_PYTHON_EMBED:-$cache/python-3.12.10-embed-amd64.zip}" "$out/refpy" || exit 1
printf 'python312.zip\n.\nZ:%s\n' "$src" > "$out/refpy/python312._pth"
export WINEPATH="Z:$out/refpy"
python3 tools/p3/tests/orpheus_mods/run_tests.py --tool "$run" --wine --work "$out/cases" || rc=1
python3 tools/p3/tests/orpheus_mods/docs_examples.py --exe "$run" || rc=1

check() {  # check NAME STATUS: one line per check
    if [ "$2" = 0 ]; then echo "ok   packed: $1"; else echo "FAIL packed: $1"; rc=1; fi
}
# the same words and exit codes as this source tree run by that python.exe, help and mistakes included; an argument with * arrives as written
mkdir -p "$out/same/ref" "$out/same/got"
both() {  # both ARGS...: run them with the reference and with the packaged program, compare
    local want wx got gx
    want=$(cd "$out/same/ref" && wine "$out/refpy/python.exe" "$src" "$@" 2>&1); wx=$?
    got=$(cd "$out/same/got" && "$run" "$@" 2>&1); gx=$?
    if [ "$want" != "$got" ] && [ $wx = $gx ]; then   # each side without those lines, said each time
        local w g wd gd
        w=$(printf '%s\n' "$want" | python3 "$wineline" --drop); wd=$?
        g=$(printf '%s\n' "$got" | python3 "$wineline" --drop); gd=$?
        [ $wd = 0 ] && { echo "     Wine's own line dropped from python.exe's answer: orpheus-mods $*"; want=$w; }
        [ $gd = 0 ] && { echo "     Wine's own line dropped from orpheus-mods.exe's answer: orpheus-mods $*"; got=$g; }
    fi
    want=${want//, checkout)/, bundled)} want=${want//(checkout)/(bundled)}
    [ "$want" = "$got" ] && [ $wx = $gx ]; check "same as the source tree: orpheus-mods $* (exit $gx)" $?
}
both
both --help
both check --help
both 'no*such'
both check 'missing*folder'
both new m1
both check m1 --target w64
both doctor m1 --target w64
# a mod manager's folders: spaces and letters outside ASCII, the program and the mod
far="$out/Aemulus Package Manager/Packages/Persona 3 FES/Ünïcode mods ★"
mkdir -p "$far" && cp -R "$tool/orpheus-mods.exe" "$tool/orpheus-mods-files" "$far/" && cd "$far" || exit 1
wine "$far/orpheus-mods.exe" new "Sküld mod" > new.txt 2>&1; [ $? = 0 ] && [ -f "Sküld mod/mod.toml" ]
check "new in a folder with spaces and non-ASCII letters" $?
wine "$far/orpheus-mods.exe" check "Sküld mod" --target w64 > check.txt 2>&1; grep -q '^Result: ' check.txt && grep -q 'Sküld\|sk-ld-mod' check.txt
check "check of that mod by its name" $?
# a deep program folder (220 characters as Windows sees it, "Z:" included). Windows loads python312.dll there only by the \\?\ form; Wine's
# loader has no such limit (and its Python cannot join paths from about 228 on, with the form or without), so what is checked here is that the
# tool runs from there and the form the starter hands on, printed by a probe in place of this copy's boot.py
deep=$out/deep
while [ ${#deep} -lt 170 ]; do deep=$deep/dddddddddddddddddddddddddddddddddddddddd; done
deep=$deep/$(printf '%0*d' $((217 - ${#deep})) 0)
mkdir -p "$deep" && cp -R "$tool/orpheus-mods.exe" "$tool/orpheus-mods-files" "$deep/"
[ ${#deep} = 218 ] && said=$(wine "$deep/orpheus-mods.exe" --help 2>&1) && case $said in "usage: orpheus-mods"*) true ;; *) false ;; esac
check "runs from a folder of $((${#deep} + 2)) characters" $?
printf 'print(__file__)\n' > "$deep/orpheus-mods-files/boot.py"
said=$(wine "$deep/orpheus-mods.exe" 2>&1 | tr -d '\r')
case $said in '\\?\'*boot.py) true ;; *) false ;; esac; check "a deep folder is used in the \\\\?\\ form" $?
# the player's own Python settings are not read
PYTHONHOME=/nowhere PYTHONPATH=/nowhere "$run" --help > /dev/null 2>&1; [ $? = 0 ]; check "PYTHONHOME / PYTHONPATH are ignored" $?
# nothing is written beside the program
[ -z "$(find "$tool" "$far/orpheus-mods-files" -name __pycache__)" ]; check "no __pycache__ is written" $?
# without its folder it says what to do
mkdir -p "$out/alone" && cp "$tool/orpheus-mods.exe" "$out/alone/"
said=$(wine "$out/alone/orpheus-mods.exe" --help 2>&1); x=$?
[ $x = 2 ] && case $said in *"cannot load orpheus-mods-files"*"Windows error "[0-9]*) true ;; *) false ;; esac
check "without orpheus-mods-files: names the file and Windows' error, exit 2" $?
wineserver -w
[ $rc = 0 ] && echo "orpheus-mods packed tests: ok" || echo "orpheus-mods packed tests: FAILED"
exit $rc
