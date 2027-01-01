#!/usr/bin/env bash
# Disc-free counterparts of tools/p3/tests/*.sh; those scripts drive a remote host.
set -euo pipefail
build=$PWD
cd /orpheus/src
tests=tools/p3/tests
platform=src/platform
flags=(-O2 -g1 -Iinclude -ffp-contract=off -fno-strict-aliasing -fwrapv -D_FILE_OFFSET_BITS=64)
run=()
if [[ $TARGET == windows-x64 ]]; then
    cc=/opt/llvm-mingw/bin/x86_64-w64-mingw32-clang
    flags+=(-mno-ms-bitfields -I/opt/p4win64/include)
    os=os_win32.c
    libs=(-L/opt/p4win64/lib -lSDL3 -lwinhttp -lshell32 -lole32)
    cp /opt/p4win64/bin/*.dll "$build/"
    export WINEPREFIX=/tmp/wine WINEDEBUG=-all WINEDLLOVERRIDES='winedbg.exe=d;mscoree,mshtml='
    run=(wine)
    exe=p3pc.exe
else
    cc=clang
    flags+=(-fPIC)
    os=os_posix.c
    libs=(-lSDL3 -lm -lpthread)
    exe=p3pc
fi
"$cc" "${flags[@]}" -I"$platform/config" -I"$platform/files" "$tests/p4iso_cache_test.c" \
    "$platform/config/p4elf_cache.c" "$platform/files/iso9660.c" "$platform/content_digest.c" -o "$build/cache.exe"
"$cc" "${flags[@]}" -I"$platform/files" "$tests/disc_check_test.c" "$platform/files/disc_check.c" "$platform/files/iso9660.c" -o "$build/disc.exe"
for t in mods_folder reloaded; do
    "$cc" "${flags[@]}" -Isrc -I"$platform/files" "$tests/${t}_test.c" "$platform/files/mods_folder.c" "$platform/files/reloaded.c" \
        "$platform/files/vfs.c" "$platform/files/iso9660.c" "$platform/content_digest.c" "$platform/os/$os" "${libs[@]}" -o "$build/$t.exe"
done
# whose run it is and where a player's saves and settings go (p4cfg_player_run, p4iso_prepare, --import-save): no disc
"$cc" "${flags[@]}" -Isrc -I"$platform/config" -I"$platform/files" "$tests/savedir_test.c" "$platform/config/p4iso.c" \
    "$platform/config/p4cfg.c" "$platform/config/p4elf_cache.c" "$platform/memcard/import_entry.c" "$platform/files/iso9660.c" "$platform/content_digest.c" \
    "$platform/os/$os" "${libs[@]}" -o "$build/savedir.exe"
# the launch planner (corpus + permutations) and the mods gate (safe mode, all-or-nothing, drift, boot record): tools/p3/tests/modgate.sh
"$cc" "${flags[@]}" -I"$platform/mod" "$tests/modplan_test.c" "$platform/mod/modplan.c" "$platform/content_digest.c" -o "$build/modplan.exe"
"$cc" "${flags[@]}" -Isrc -I"$platform/files" -I"$platform/mod" -include p4pc/compat.h -DP3_MODAPI=1 -DP3GATE_NO_SDL=1 -DP3GATE_TEST=1 \
    "$tests/modgate_test.c" "$platform/mod/modgate.c" "$platform/mod/modplan.c" "$platform/content_digest.c" "$platform/files/mods_folder.c" \
    "$platform/files/reloaded.c" "$platform/files/vfs.c" "$platform/files/iso9660.c" "$platform/mod/p3mod_host.c" "$platform/mod/p3mod_bridge.c" \
    "$platform/mod/p3mod_registry.c" "$platform/mod/p3mod_trace.c" "$platform/mod/p3mod_broker.c" "$platform/mod/modcaps.c" "$platform/mod/modwire.c" "$platform/os/$os" "${libs[@]}" -o "$build/modgate.exe"
# the same gate with the player's settings: the save folder they name is never a developer run's card (dev-kept)
"$cc" "${flags[@]}" -Isrc -I"$platform/files" -I"$platform/mod" -include p4pc/compat.h -DP3_MODAPI=1 -DP3GATE_TEST=1 \
    "$tests/modgate_test.c" "$platform/mod/modgate.c" "$platform/mod/modplan.c" "$platform/content_digest.c" "$platform/files/mods_folder.c" \
    "$platform/files/reloaded.c" "$platform/files/vfs.c" "$platform/files/iso9660.c" "$platform/mod/p3mod_host.c" "$platform/mod/p3mod_bridge.c" \
    "$platform/mod/p3mod_registry.c" "$platform/mod/p3mod_trace.c" "$platform/mod/p3mod_broker.c" "$platform/mod/modcaps.c" "$platform/mod/modwire.c" \
    "$platform/config/p4cfg.c" "$platform/os/$os" "${libs[@]}" -o "$build/modgate-kept.exe"
# the texture pack converter (src/render/p4texconv.c): ASTC / BC7 error, the in-place GS alpha remap, the blob format (synthetic images, no pack)
"$cc" "${flags[@]}" -Isrc/render -Ithird_party -w -DLODEPNG_NO_COMPILE_ENCODER -DLODEPNG_NO_COMPILE_DISK -DLODEPNG_NO_COMPILE_CPP "$tests/texpack_test.c" \
    src/render/p4texconv.c src/render/p4content_mips.c third_party/lodepng/lodepng.c third_party/bc7enc/bc7enc.c -lm -o "$build/texpack.exe"
"$cc" "${flags[@]}" -I"$platform" "$tests/p4update_managed_test.c" "$platform/diag/p4update.c" \
    "$platform/diag/p4update_net.c" "$platform/config/p4cfg.c" "$platform/os/$os" "${libs[@]}" -o "$build/managed.exe"
# the extras' switches: off until turned on, and where they are in effect (include/p4pc/qol.h)
"$cc" "${flags[@]}" -I"$platform" "$tests/qol_test.c" "$platform/qol.c" "$platform/config/p4cfg.c" "$platform/os/$os" "${libs[@]}" -o "$build/qol.exe"
# Quick travel's rules: a dry run of a door reads and writes nothing, and only what open doors lead to is offered (scripts and field packs made by the test)
"$cc" "${flags[@]}" "$tests/qtravel_test.c" "$platform/qtravel.c" "$platform/qtravel_dry.c" -o "$build/qtravel.exe"
# the CONFIG page's capitals (include/p4pc/letters.h): the archive, the cut of a letter, the letters drawn by code
"$cc" "${flags[@]}" -Isrc/render "$tests/letters_test.c" src/render/p4gl_letters_core.c "${libs[@]}" -lm -o "$build/letters.exe"
# no config/mirror_fixes.txt row may put code between a `// FUN_` marker and its function: the function table would give the address to that code
python3 "$tests/mirror_marker_test.py"
# nor may a port fragment (include/p4pc/*_game.inc) be pasted there
python3 "$tests/port_fragment_test.py"
# the 64-bit rewriter's layout checks: a dump that fails or cannot be read stops the build, on each 64-bit target's i386 compile (the clang
# this build's rewriter runs)
python3 "$tests/layout_oracle_test.py" --cache "$build/CMakeCache.txt"
# video.aspect = auto and a hand-written N:M take the game's 16:9 or 4:3 layout, never a shape of their own
timeout 300 python3 "$tests/wide_auto_test.py"
# "Choose skills": every skill the game's draw can give is offered; "Everyone's gear": the member list, who can be changed, the floor's figures
# (they run what they build, so with the build machine's own compiler: $cc is the cross compiler on windows-x64)
timeout 300 python3 "$tests/qol_skills_test.py" --cc cc
timeout 300 python3 "$tests/qol_equip_test.py" --cc cc
# the extras' code in the game (the tagged mirror fixes and overrides), run with stand-ins on the build machine: off is the line it replaced
timeout 300 python3 "$tests/qol_hooks_test.py" . "$build/qol-hooks" cc
# Direct commands: who gets the wheel, what a save gets, what a friend's wheel may take (include/p4pc/qol_direct.h)
"$cc" "${flags[@]}" "$tests/qol_direct_test.c" "$platform/qol_direct.c" -lm -o "$build/qol_direct.exe"
timeout 300 python3 "$tests/qol_direct_hooks_test.py" . "$build/qol-direct-hooks" cc
"$cc" "${flags[@]}" "$tests/cbs_import_test.c" third_party/miniz/miniz_tinfl.c -o "$build/cbs.exe"
"$cc" "${flags[@]}" -DLODEPNG_NO_COMPILE_ENCODER -DLODEPNG_NO_COMPILE_DISK -DLODEPNG_NO_COMPILE_CPP "$tests/lodepng_test.c" third_party/lodepng/lodepng.c -o "$build/lodepng.exe"
# every GS ALPHA value the game sets has a GL blend mapping that gives the GS result (src/render/p4gl_gsalpha.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/gs_alpha_test.c" -lm -o "$build/gsalpha.exe"
# the environment-map pass's vertex colour is the material colour times the coefficient, as the PS2 draws it (src/render/p4gl_envcolor.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/env_color_test.c" -lm -o "$build/envcolor.exe"
# a texture pack image is read at the screen pixel above 1x, inside the PS2's own samples; the game's pictures keep the PS2 pixel (src/render/p4gl_packsample.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/pack_sample_test.c" -lm -o "$build/packsample.exe"
# the movies' ADX decoder against the PS2 decoder's arithmetic, in both rounding modes
"$cc" "${flags[@]}" -Isrc/movie "$tests/adx_dec_test.c" src/movie/adx_dec.c "${libs[@]}" -Wl,-Bstatic -lpthread -Wl,-Bdynamic -lm -o "$build/adx_dec.exe"
for test in ee_add_inline ee_libm_p3 ee_div; do
    objects=()
    case $test in
        ee_add_inline) unit=$tests/ee_add_inline_unit.c ;;
        ee_libm_p3) unit=$platform/ee_libm.c ;;
        ee_div) unit='' ;;
    esac
    if [[ -n $unit ]]; then
        python3 tools/ee_float_cc.py --modes=div,sqrt,addhw "$cc" "${flags[@]}" -c "$unit" -o "$build/$test.o"
        objects+=("$build/$test.o")
    fi
    "$cc" "${flags[@]}" "$tests/${test}_test.c" "$platform/ee_float.c" "${objects[@]}" -lm -o "$build/$test.exe"
done
# rumble: the game's two libpad calls through ps2_pad.c and pad_sdl.c to a virtual controller that records what it is told (no window, no disc)
"$cc" "${flags[@]}" -Isrc -I"$platform/pad" "$tests/rumble/test.c" "$tests/rumble/stubs.c" "$platform/pad/ps2_pad.c" "$platform/pad/walk_script.c" \
    "$platform/config/p4cfg.c" "$platform/os/$os" "${libs[@]}" -lm -o "$build/rumble.exe"
cd "$build"
"${run[@]}" "./$exe" --version | tee version.txt
grep -F "(commit ${P4PC_CHECK_SHA:0:12})" version.txt
for test in cache disc managed cbs mods_folder reloaded texpack lodepng adx_dec ee_libm_p3 ee_div ee_add_inline gsalpha envcolor packsample letters; do
    timeout 300 "${run[@]}" "./$test.exe"
done
timeout 300 "${run[@]}" ./qol.exe "$build/qol-test.ini"
timeout 300 "${run[@]}" ./qol_direct.exe
timeout 300 "${run[@]}" ./qtravel.exe
rm -rf "$build/savedir-work"
for scenario in dev-kept notice; do
    timeout 300 "${run[@]}" ./modgate-kept.exe "$build/modgate-kept-work" "$scenario"
done
for scenario in audio plain switch old-audio old-plain old-answer both both-unseen older future empty managed-old managed-newer managed-story managed-both managed-nothing named moddev kept kept-import import-first import-both kept-hand unplugged unplugged-both typo moved two-versions mods-notice stop-notice ownconfig; do
    LANG=C.UTF-8 timeout 60 "${run[@]}" ./savedir.exe "$build/savedir-work" "$scenario" # Wine needs a UTF-8 locale for the folder's name
done
for end in quit exit; do
    timeout 300 "${run[@]}" ./rumble.exe "$end"
done
timeout 300 "${run[@]}" ./modplan.exe /orpheus/src/tools/p3/tests/modplan/*.plan
for scenario in off safe safe-env armed drift-open drift-mount drift-tex drift-tex-worker bad-folder bad-rules rules-host-refused boot; do
    timeout 300 "${run[@]}" ./modgate.exe "$build/modgate-work" "$scenario"
done
for start in 1 2; do
    timeout 300 "${run[@]}" ./modgate.exe "$build/modgate-work" cache-run "$start"
done
for want in legacy legacy off legacy; do
    timeout 300 "${run[@]}" ./modgate.exe "$build/modgate-work" boot-run "$want"
done
if [[ $TARGET == windows-x64 ]]; then
    # the launcher a mod manager is pointed at (src/platform/win32/pcsx2_orpheus.c, docs/MODS.md "One-time setup"): it starts the p3pc.exe
    # beside it with the arguments, folder and environment it was given and exits with that program's exit code (tools/p3/tests/launcher.sh)
    timeout 300 bash "/orpheus/src/$tests/launcher.sh" "$cc" "$build" wine
    # orpheus-mods as the Windows package holds it (the starter of this build, CPython's embeddable package, the tool's sources)
    (cd /orpheus/src && timeout 900 bash "$tests/orpheus_mods_packed.sh" "$build" "$build/modtool")
fi
