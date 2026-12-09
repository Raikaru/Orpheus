# Measuring the port's overhead and its frame-rate drops (2026-12-08)

The plan and the numbers are in [`OVERHEAD-PLAN.md`](OVERHEAD-PLAN.md). This page is the method: every switch and tool that produced them. Everything here is
**dev-only, off by default and neutral**: no guest state, no game result and no picture changes with any of them (the flip trace on and off and the EE count build were each run
against a build of unmodified `origin/main` on `newgame-4-18-exit`: 74 steps, largest flip difference 0, the same audio sha256; OVERHEAD-PLAN.md section 1).

## In the game (switches)

| switch | what | where |
|---|---|---|
| `P4PC_FLIP_TRACE=<csv>` | one row per flip, real-time **and** under `P4PC_TURBO` (`P4PC_PACE_TRACE` is real-time only): `flip,now_ns,wall_ns,cpu_ns,idle_ns,cyc,tsc` = the host clock (the clock of the `PROF-SPAN` / `PROF-AT` records), the time since the previous flip, the game thread's CPU time over it (Windows: the 15.6 ms tick, so `cyc` / `tsc` = `QueryThreadCycleTime` and `RDTSC` over the interval give the real share), the scheduler's wait for a tick (real-time only: `wall - idle` is the frame's own time) | `src/platform/kernel_thread.c`, `p4_os_thread_cycles` in `src/platform/os/` |
| `P4PC_STALL_TEST=<period_ms>,<stall_ms>[,<from_flip>]` | the game thread sleeps `stall_ms` between two frames once the host clock is `period_ms` past the last stall (real-time runs only; a virtual-clock run ignores it): the GL driver's swap stalls without a GPU, for measuring what a stall does to the audio streams (`audio stream gap`, docs/p3/OVERHEAD-PLAN.md section 8.2, `tools/p3/test/audio_stall.route`) | `src/platform/kernel_thread.c` |
| `-DCMAKE_C_FLAGS=-DP4PC_VU0_COUNT=1` / `=-DP4PC_VU0_CHECK=1` | the VU0 audit builds: the pin's register effects plus a per-lane taint and a counter of the game's reads of a provider's leftover (`p4pc vu0_count:` lines at exit and every 2^15 provider calls), or the variant run beside the pin's code on every provider call with the memory results and the kept register lanes compared (`p4pc vu0_check:`). Neither changes what the game computes (docs/p3/OVERHEAD-PLAN.md section 8.1) | `include/p4pc/vu0.h`, `src/vu0.c`, `config/rwclean/port/rwc_vu0.c` |
| `-DP4_EE_COUNT=ON` (cmake) | counts every call of the EE adder / divider / square root and how often the EE result differs from the host's plain round-toward-zero unit; a `p4pc ee_count: flip N key=value...` line every 1000 flips. **Since an earlier batch (2026-12-08) the adds are inline** (`P4_EE_FLOAT_OPS` `addhw`) and the `add_*` counters stay 0: for the census of section 3 build with `-DP4_EE_FLOAT_OPS=div,sqrt,add` (the adds as calls, as in an earlier batch), for the proof that the inline adder equals the integer one with `-DP4_EE_FLOAT_OPS=div,sqrt,addhwchk` (`add_checked`, `add_check_bad`: must be 0); the divider's short path is off in a counting build | `src/platform/ee_float.c`, `cmake/p3/100-port.cmake` |
| existing | `P4PC_PROFILE_SPANS=1` (+ `_SLOW_US=500`), `P4PC_GL_HITCH_TRACE=<csv>`, `P4PC_PROFILE=<hz>` + `P4PC_PROFILE_TIMESTAMPS=1`, `P4PC_KT_WHY=1`, `P4PC_FRAME_CPU_LOG=1`, `P4PC_PACE_LOG=1` (see [performance](../platform/performance.md)) | |

`P4PC_PROFILE_SPANS` costs a clock read per public heap call: do not use it for a CPU-per-frame number (the flat-out timings of OVERHEAD-PLAN.md ran with the flip trace only).

## Tools (`tools/p3/perf/`)

| tool | what |
|---|---|
| `flipstats.py` | p50/p90/p95/p99/p99.9/max of the wall, CPU and own-work frame time of a flip trace, the cadence in 60 Hz ticks, the worst flips; `--window BENCH` takes the route's `BENCH_START..BENCH_END` flips |
| `tabulate.py` | the same as one markdown table over many runs |
| `spikes.py` | what each slow frame was doing: the overlap of the flip's interval with the spans (heap, file reads, audio, sleeps), the GL hitch rows (swap, buffer / texture upload, compile, sync) and, with `--bin --hz`, the CPU samples by category |
| `stallsplit.py` | splits every frame's work into the GL driver's stalls (swap rows, other rows of 1 ms or more) and the rest (the game's own CPU work plus waits nobody saw); how many long frames would be short without the GL stalls |
| `perfrec.sh` | on a Linux run host, beside a game that `rrun.sh` started: `perf record -e instructions:u -e cycles:u` of the game thread (CLOCK_MONOTONIC, the flip trace's clock) to `~/orpheus/perf-TAG.pPERIOD.txt.gz`; a tag ending in `-cg` records call graphs and prints the caller report |
| `perfcat.py` | instructions, cycles and IPC per frame by **category** from that record: every sample is resolved with `llvm-symbolizer --inlines`, so a pc inside an inlined helper counts for the helper; the categories are the rules in `profcat.py` |
| `perfflips.py` | instructions per **frame** (p50 / p95 / p99 / max of the game-owned instructions, the worst frames' category breakdown): the frame-time distribution of the CPU work alone, independent of the machine's load |
| `profcat.py` | the same categories for the in-game sampler (`P4PC_PROFILE`; Linux samples are CPU time, Windows samples are wall time) |
| `vu0_live.py` | the static half of the VU0 register audit: which reads of a provider's leftover registers any code in the build can make (section 8.1) |
| `callers.py` | who calls the EE float helpers: a call-graph record (`perfrec.sh` for a tag ending in `-cg`), the callers' share by function and category |
| `abtable.py`, `quiettable.py`, `turbotable.py` | the interleaved A/B table of the frame-drop configurations (`bench/e-short.route`), the quiet-machine repeat, and the flat-out CPU per frame of win32 / win64 |
| `censustable.py` | the category x scene table from `perfcat.py --json` files |
| `eecount.py` | the EE float census (calls per frame, the share where the EE rule matters) from a `P4_EE_COUNT` build's lines |
| `loadmon.py` | the machine's CPU and GPU load once a second (psutil, nvidia-smi): read it beside any local timing, the machine is shared |
| `gpucorr.py` | does the share of long frames follow the machine's GPU load (20-second buckets of the real-time runs against `loadmon.csv`) |
| `flipio.py` | the flip trace reader (the cycle columns of Windows) |

A frame-time number is only as good as the machine was idle: the instruction counts of `perfcat.py` / `perfflips.py` do not move with the load, the milliseconds of a run on a shared PC or laptop do.
