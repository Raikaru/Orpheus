#!/usr/bin/env bash
# Disc-free counterparts of tools/p3/tests/*.sh; those scripts drive a remote host.
set -euo pipefail
build=$PWD
cd /orpheus/src
tests=tools/p3/tests
platform=src/platform
flags=(-O2 -g1 -Iinclude -Iengine/include -Iengine/games/p3fes -ffp-contract=off -fno-strict-aliasing -fwrapv -D_FILE_OFFSET_BITS=64)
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
"$cc" "${flags[@]}" -I"$platform/config" -I"$platform/files" -I"engine/$platform/files" "$tests/p4iso_cache_test.c" \
    "$platform/config/p4elf_cache.c" "$platform/files/iso9660.c" "engine/$platform/content_digest.c" -o "$build/cache.exe"
"$cc" "${flags[@]}" -I"$platform/files" -I"engine/$platform/files" "$tests/disc_check_test.c" "$platform/files/disc_check.c" "$platform/files/iso9660.c" -o "$build/disc.exe"
for t in mods_folder reloaded; do
    "$cc" "${flags[@]}" -Isrc -I"$platform/files" -I"engine/$platform/files" "$tests/${t}_test.c" "$platform/files/mods_folder.c" "$platform/files/reloaded.c" \
        "$platform/files/vfs.c" "$platform/files/iso9660.c" "engine/$platform/content_digest.c" "$platform/os/$os" "${libs[@]}" -o "$build/$t.exe"
done
# the launch planner (corpus + permutations) and the mods gate (safe mode, all-or-nothing, drift, boot record): tools/p3/tests/modgate.sh
"$cc" "${flags[@]}" -I"$platform/mod" "$tests/modplan_test.c" "$platform/mod/modplan.c" "engine/$platform/content_digest.c" -o "$build/modplan.exe"
"$cc" "${flags[@]}" -Isrc -I"$platform/files" -I"engine/$platform/files" -I"$platform/mod" -include p4pc/compat.h -DP3_MODAPI=1 -DP3GATE_NO_SDL=1 -DP3GATE_TEST=1 \
    "$tests/modgate_test.c" "$platform/mod/modgate.c" "$platform/mod/modplan.c" "engine/$platform/content_digest.c" "$platform/files/mods_folder.c" \
    "$platform/files/reloaded.c" "$platform/files/vfs.c" "$platform/files/iso9660.c" "$platform/mod/p3mod_host.c" "$platform/mod/p3mod_bridge.c" \
    "$platform/mod/p3mod_registry.c" "$platform/mod/p3mod_trace.c" "$platform/mod/p3mod_broker.c" "$platform/mod/modcaps.c" "$platform/mod/modwire.c" "$platform/os/$os" "${libs[@]}" -o "$build/modgate.exe"
# the texture pack converter (src/render/p4texconv.c): ASTC / BC7 error, the in-place GS alpha remap, the blob format (synthetic images, no pack)
"$cc" "${flags[@]}" -Isrc/render -Iengine/src/render -Ithird_party -w -DLODEPNG_NO_COMPILE_ENCODER -DLODEPNG_NO_COMPILE_DISK -DLODEPNG_NO_COMPILE_CPP "$tests/texpack_test.c" \
    src/render/p4texconv.c engine/src/render/p4content_mips.c third_party/lodepng/lodepng.c third_party/bc7enc/bc7enc.c -lm -o "$build/texpack.exe"
"$cc" "${flags[@]}" -I"$platform" -I"engine/$platform" "$tests/p4update_managed_test.c" "$platform/diag/p4update.c" \
    "$platform/diag/p4update_net.c" "$platform/config/p4cfg.c" "$platform/os/$os" "${libs[@]}" -o "$build/managed.exe"
"$cc" "${flags[@]}" -Ithird_party "$tests/cbs_import_test.c" third_party/miniz/miniz_tinfl.c -o "$build/cbs.exe"
"$cc" "${flags[@]}" -DLODEPNG_NO_COMPILE_ENCODER -DLODEPNG_NO_COMPILE_DISK -DLODEPNG_NO_COMPILE_CPP "$tests/lodepng_test.c" third_party/lodepng/lodepng.c -o "$build/lodepng.exe"
# every GS ALPHA value the game sets has a GL blend mapping that gives the GS result (src/render/p4gl_gsalpha.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/gs_alpha_test.c" -lm -o "$build/gsalpha.exe"
# the environment-map pass's vertex colour is the material colour times the coefficient, as the PS2 draws it (src/render/p4gl_envcolor.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/env_color_test.c" -lm -o "$build/envcolor.exe"
# a texture pack image is read at the screen pixel above 1x, inside the PS2's own samples; the game's pictures keep the PS2 pixel (src/render/p4gl_packsample.h)
"$cc" "${flags[@]}" -Isrc/render "$tests/pack_sample_test.c" -lm -o "$build/packsample.exe"
# the movies' ADX decoder against the PS2 decoder's arithmetic, in both rounding modes
"$cc" "${flags[@]}" -Isrc/movie -Iengine/src/movie "$tests/adx_dec_test.c" src/movie/adx_dec.c "${libs[@]}" -Wl,-Bstatic -lpthread -Wl,-Bdynamic -lm -o "$build/adx_dec.exe"
for test in ee_add_inline ee_libm_p3 ee_div; do
    objects=()
    case $test in
        ee_add_inline) unit=$tests/ee_add_inline_unit.c ;;
        ee_libm_p3) unit=engine/$platform/ee_libm.c ;;
        ee_div) unit='' ;;
    esac
    if [[ -n $unit ]]; then
        python3 tools/ee_float_cc.py --modes=div,sqrt,addhw "$cc" "${flags[@]}" -c "$unit" -o "$build/$test.o"
        objects+=("$build/$test.o")
    fi
    "$cc" "${flags[@]}" "$tests/${test}_test.c" "$platform/ee_float.c" "${objects[@]}" -lm -o "$build/$test.exe"
done
cd "$build"
"${run[@]}" "./$exe" --version | tee version.txt
grep -F "(commit ${P4PC_CHECK_SHA:0:12})" version.txt
for test in cache disc managed cbs mods_folder reloaded texpack lodepng adx_dec ee_libm_p3 ee_div ee_add_inline gsalpha envcolor packsample; do
    timeout 300 "${run[@]}" "./$test.exe"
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
fi
