# Differential builds (docs/p3/bug-classes.md class 22)

Build the mirror in variants that must agree, run the same routes on each, compare. Everything here is a dev tool: no game data, no effect on a normal build.

```sh
# 1. builds on <build-host> (the host lock, one build at a time; --head = the committed tree), each in a build directory of its own
rbuild.sh --head --build base
rbuild.sh --head --build zero --cmake "-DP3_DECOMP_EXTRA_FLAGS=-ftrivial-auto-var-init=zero"
rbuild.sh --head --build pat  --cmake "-DP3_DECOMP_EXTRA_FLAGS=-ftrivial-auto-var-init=pattern"            # + -DCMAKE_C_FLAGS=-ftrivial-auto-var-init=pattern: the port and the RW library too
rbuild.sh --head --build ubsan --cmake "-DP3_DECOMP_EXTRA_FLAGS=-fsanitize=undefined,float-cast-overflow;-fsanitize-recover=undefined,float-cast-overflow;-fno-sanitize=vptr -DCMAKE_EXE_LINKER_FLAGS=@/orpheus/rt/ubsan.rsp -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY -DP3_HOST_EXTRA_LIBS=/orpheus/rt/x/usr/lib/llvm-19/lib/clang/19/lib/linux/libclang_rt.ubsan_standalone-i386.a"
rbuild.sh --head --build hfill --cmake "-DCMAKE_C_FLAGS=-DP3_HEAP_FILL=1 -DCMAKE_EXE_LINKER_FLAGS=-Wl,--wrap=H_Malloc,--wrap=H_Free -DP3_HOST_EXTRA_NAMES=__real_H_Malloc;__real_H_Free"
# 2. the same routes on each binary (4 at a time; the first run copies the binary to the run host)
tools/p3/diffbuild/runset.sh base  out/<home>/p3pc-base  "ng fn mono tv tg title em mbt gr j1"
tools/p3/diffbuild/runset.sh zero  out/<home>/p3pc-zero  "ng fn mono tv tg title em mbt gr j1"
tools/p3/diffbuild/runset.sh hc1   out/<home>/p3pc-hfill "ng fn mono tv tg title em mbt gr j1" -e P4PC_HEAP_CHECK=1 -e P4PC_HEAP_CHECK_CONTINUE=1
# 3. compare (evidence directory: DIFFBUILD_EVIDENCE)
python tools/p3/diffbuild/cmp.py base zero -mb ng fn mono tv tg title em mbt gr j1      # SAME / DIFF per route: state lines, step flips, audio
python tools/p3/diffbuild/lines.py base hc1 tv                                          # the first differing printf line of the game
python tools/p3/diffbuild/ubsan_report.py $DIFFBUILD_EVIDENCE/remote-ub-ubsan-*.out     # sanitizer reports by class
```

`runset.sh` passes any further arguments to `rrun.sh` (`-e VAR=VAL`, `--win32`, `--gdb FILE`). `P4PC_LOG_RANDOM=N` / `P4PC_LOG_EFFRNG=N` print the RpRandom and effect-generator draws with their flips: the first draw whose flip or value differs says where two runs part; a gdb script with `break p4pc_rng_value if *(unsigned*)($ebp+8) == N` and `bt` says who drew it. The sanitizer runtime archives come from the Debian `libclang-rt-19-dev` packages (see the class 22 section).

`heapcmp.py A.out B.out` compares the guest heap's allocation SEQUENCE of two runs (class 22 / 23): the `PROF-SPAN heap.*` records that `P4PC_PROFILE_SPANS=1` already prints (no rebuild), balanced malloc+free pairs removed; it names the first operation whose kind or result address differs and the port-originated requests whose size differs between targets (a struct with host pointers is 36 bytes on i386 and 40 on x86-64). `P4PC_PORT_ARENA=<MB>` moves those blocks out of the guest heap (docs/p3/bug-classes.md class 25).
