# The emulator-style overhead of Orpheus, the frame-rate drops, and a plan to remove the first and fix the second

2026-12-08, Orpheus `main` 53791fa + dev-only measurement instrumentation (landed from a work branch; nothing else changed).
Evidence: `<evidence>/` (`runs/` = every flip trace, GL / span output and run log, the category and per-frame JSON, the call-graph report; the run scripts and `loadmon.csv` beside; the raw `perf` records, about 400 MB, were deleted after the analysis: `tools/p3/perf/perfrec.sh` makes them again). The method and every tool are in
[`OVERHEAD.md`](OVERHEAD.md) (`tools/p3/perf/`). Every number below is measured on this tree unless it says "estimate".

**Honest limits, stated once.** (1) The Windows PC and the Linux laptop are shared: at the time of the runs the PC's GPU was 24-67% busy on average with other programs (the shell, a browser, other users'
games; `loadmon.csv`) and the laptop ran 4 of Izanagi's games. The game ran at below-normal priority, and **my own analysis jobs (python, `llvm-symbolizer`, one core each, normal priority) ran on the same PC during many of the runs**: a confound I did not control and cannot subtract (the machine has 24 hardware threads and the load stayed at 27-52% CPU, but I cannot say what it did to a swap that blocks inside the driver). Milliseconds are therefore *a* run of a shared machine, one run per cell, not a median; **instruction counts** (perf, <shared-host>) do not
depend on the load and are the numbers the plan is built on. (1b) Local runs are hidden-window, below-normal-priority, dummy-audio runs (`lrun.sh`'s rules for the local machine): the present path of a hidden window is not a player's visible window, so the swap stalls of section 0 are proven for the harness's present path and
the game's blocking call, not for the maintainer's desktop session (the maintainer's report and these numbers agree in kind; a visible-window run needs the maintainer's go). (2) No 3DS, PSP or ARM was run: the ARM11 budget (section 5) converts measured x86 instructions with stated assumptions.
(3) The bench scenes are idle scenes (a hero standing, a menu, a wheel waiting): the one real play route measured (`visit`: a floor and two fights, `day`: a day change) is in the tables, but
nothing heavier (a Persona summon's effects, a full-screen cut-in) was run. (4) The retail oracle (`docs/p3/ORACLE.md`) was not run in this work; where it is named below it is the guard the plan asks for.

---

## 0. Frame-rate drops (the maintainer sees them)

### 0.1 Answer in four lines

1. **On the local machine the long frames are the GL driver blocking, not the game's CPU.** In real time on win32 (the harness default, render thread off), of the frames whose own work (wall minus the wait for the tick) is over 50 ms, **10 of 11 in the lounge, 85 of 85 in
   the Tartarus entrance and 32 of 38 in the camp menu are `SDL_GL_SwapWindow` stalls** (50 ms to 6 s); remove the swap's time and the game's own work is 11.6 ms at p99.9 in the lounge and 26 ms
   in the entrance. The long frames come in episodes that follow the machine's GPU load (198 twenty-second buckets of the real-time runs, `gpucorr.py`: r = 0.61; **0.15-0.3% of frames over 50 ms at a GPU load under 45%, 2.15% at 45% or more**, worst bucket 7.9%). A repeat of the entrance with nothing of mine running (0.4): 26 frames over 50 ms of 3000 at a 24% GPU load, **65, 224 and 254 at 61-67%**; but the same two scenes run once more at 46-55% had only 19 and 21, so the onset is somewhere around 55-60% and a single run proves the kind of stall, not its rate.
2. **On Linux/Mesa (the Radeon laptop, shared with four of Izanagi's games) the long frames were `glBufferData` of the per-frame skinned vertices** (`skin_upload`, `GL_DYNAMIC_DRAW`, 12-58 KB): in one of two
   corridor runs with the default (CPU) skinning, all ten frames over 200 ms (0.4-1.7 s each, a burst around flips 3,890-4,000) were one of those calls; the repeat had none; both runs with GPU skinning
   (`P4PC_GPU_SKIN=1`) had none (max 77 and 80 ms). So: intermittent, load-driven, and in the one call the game makes per skinned draw per frame. GPU skinning also cut the game thread's CPU by 22% (2.37-2.56 against 3.02-3.18 ms).
3. **The game's own CPU work has no spikes in these routes**: instructions per frame outside the driver have p99.9 = 3.5 M (the `visit` route, a floor and two fights, 4,810 frames; the median is 1.5 M) except
   the frames that save a screenshot (8-9 M: `tdefl`, the PNG encoder of a capture, never in a player run). That is about a millisecond on the local machine; with section 5's assumptions it is 8 ms on a New 3DS and 33 ms (a whole frame) on an old one.
4. **Audio drops out when the game thread stalls**: `audio stream gap` lines up to 2.4 s (win32 camp menu; 1-58 per run); the ADX streams are refilled from the game thread.

### 0.2 The distributions (flip trace, `P4PC_FLIP_TRACE`; ms between two flips; 3000-flip windows = 100 s at 30 flips/s; the retail cadence is 33.3 ms)

**win32, real time, render thread off (the harness default), hidden window, below-normal priority, one run per row** (`local-oh1-w32-<scene>-rt`):

| scene | flips | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 | >200 | machine GPU load during the run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lounge | 3000 | 28.9 | 33.4 | 49.5 | 50.9 | 112.5 | 297.1 | 205 | 94 | 7 | 1 | 33% |
| camp menu | 3000 | 26.1 | 33.4 | 50.2 | 104.1 | 417.8 | 1958.9 | 331 | 181 | 35 | 12 | 33% |
| Tartarus entrance | 3000 | 25.5 | 33.4 | 66.9 | 141.8 | 259.3 | 1009.2 | 440 | 287 | 77 | 11 | 35% |
| Thebel corridor | 3000 | 29.3 | 33.3 | 33.9 | 50.3 | 155.1 | 182.1 | 124 | 45 | 7 | 0 | 33% |
| fight, command wheel | 3000 | 29.2 | 33.3 | 33.9 | 50.5 | 111.1 | 183.9 | 127 | 58 | 6 | 0 | 35% |
| `visit` (floor, 2 fights) | 4390 | 29.2 | 33.3 | 34.0 | 52.1 | 114.5 | 127.0 | 220 | 95 | 7 | 0 | 30% |
| `day` (4/21 lounge to the 4/22 entrance, flips 600-5600) | 5000 | 29.4 | 33.3 | 33.9 | 50.3 | 99.2 | 200.7 | 205 | 83 | 4 | 1 | 28% |

*The same two worst rows run again 90 minutes later (render thread off, GPU load 46% and 55%)*: Tartarus entrance p99 49.7, p99.9 58.2, max 495.9 ms, 64 frames over 34 ms, 19 over 50, 1 over 100; camp menu p99 49.8, p99.9 96.1, max 154.6 ms, 47 / 21 / 3 frames over 34 / 50 / 100 ms
(`runs/local-oh1-w32-{e,d}-rt-rt0.*`). Same binary, same switches, a ten times lower rate of long frames: the stalls are episodes of this machine, not a constant of the scene.

**win32, real time, render thread ON (the player default: `P4PC_RENDER_THREAD=1`)**: same scenes, run later, at a GPU load that was 26-62% (it moved, so the rows are NOT comparable with the table above row by row; section 0.4 has the interleaved A/B):

| scene | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 | >200 | GPU load |
|---|---|---|---|---|---|---|---|---|---|---|---|
| lounge | 20.7 | 33.4 | 74.7 | 216.2 | 1765.5 | 6242.3 | 435 | 266 | 110 | 33 | 59% |
| camp menu | 25.7 | 33.3 | 34.6 | 113.4 | 1182.8 | 2601.5 | 185 | 87 | 37 | 17 | 45% |
| Tartarus entrance | 25.2 | 33.4 | 50.1 | 101.7 | 1230.1 | 3679.2 | 300 | 160 | 35 | 8 | 62% |
| Thebel corridor | 29.8 | 33.3 | 33.8 | 36.2 | 85.6 | 107.0 | 76 | 17 | 2 | 0 | 39% |
| fight, command wheel | 29.8 | 33.3 | 33.8 | 49.7 | 73.3 | 119.1 | 86 | 14 | 2 | 0 | 37% |
| `visit` | 29.6 | 33.3 | 33.9 | 50.0 | 116.2 | 142.7 | 145 | 38 | 5 | 0 | 26% |

**Linux i386, real time, render thread on, Radeon Vega (radeonsi) on <picture-host> (load average 6-10 of 12, 4 of Izanagi's games running)**:

| scene | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|
| lounge | 30.0 | 33.3 | 33.5 | 34.0 | 35.6 | 36.1 | 32 | 0 | 0 | 0 |
| camp menu | 30.0 | 33.3 | 33.4 | 33.7 | 35.2 | 72.0 | 11 | 1 | 0 | 0 |
| Tartarus entrance | 30.0 | 33.3 | 34.0 | 35.4 | 49.9 | 95.0 | 165 | 3 | 0 | 0 |
| Thebel corridor | 27.0 | 33.3 | 33.4 | 49.9 | 1248.2 | 1747.3 | 60 | 25 | 10 | 10 |
| fight, command wheel | 29.8 | 33.3 | 33.6 | 34.3 | 49.9 | 456.8 | 59 | 3 | 1 | 1 |
| `visit` | 29.9 | 33.3 | 33.6 | 34.5 | 50.1 | 126.8 | 84 | 8 | 2 | 0 |
| `day` (flips 600-5600) | 29.8 | 33.3 | 33.7 | 36.6 | 73.9 | 108.4 | 142 | 27 | 1 | 0 |

**Flat out (`P4PC_TURBO=1`, virtual time, every frame drawn)**: no stalls at all on win32 (the lounge: p50 1.9, p99 3.4, max 8.2 ms at 497 flips/s): the swap interval is 0 and nothing waits for a blank,
while the machine's GPU was 26-35% busy as in the other runs. Thread CPU per frame (flip traces; win32 / win64, one run each, the machine shared: single cells move by +-30%): lounge 2.19 / 1.63 ms, menu 2.00 / 2.26,
entrance 2.50 / 2.87, corridor 3.24 / 3.70, fight 5.85 / 4.74: **no consistent x64 penalty** (x0.74-1.15). The game needs 2-6 ms of a 33 ms frame: the CPU is not what drops frames on a PC.

### 0.3 What the worst frames were doing (`stallsplit.py`: a frame's work = wall - idle, minus the swap rows and the other GL rows of 1 ms or more)

| run | frames >50 ms of work | of which still >50 ms without the GL rows | rest (game CPU + unseen waits) p99 / p99.9 / max |
|---|---|---|---|
| win32 rt0 lounge | 11 | 1 | 4.9 / 11.6 / 53 ms |
| win32 rt0 camp menu | 38 | 6 (the screenshot at the window's start: 599 ms) | 6.7 / 242 / 599 ms |
| win32 rt0 entrance | 85 | **0** | 10.9 / 26.1 / 33.8 ms |
| win32 rt0 fight | 10 | 4 | 11.1 / 51.9 / 78 ms |
| win32 rt0 `day` route | 9 | 5 | 10.6 / 45.6 / 81 ms |
| win32 rt1 lounge | 85 | 1 | 4.2 / 31.6 / 1663 ms |
| Linux rt1 corridor, run 1 | 11 | **0** (all 11: `buffer_data_api` 0.4-1.7 s) | 6.1 / 12.8 / 48 ms |
| Linux rt1 corridor, run 2 (same binary, same switches) | 0 | 0 | 5.2 / 6.5 / 46 ms |
| Linux rt1 corridor, `P4PC_GPU_SKIN=1`, runs 1 and 2 | 0 and 0 | 0 | 4.7 / 6.4 / 32 ms and 4.6 / 6.3 / 47 ms |

The longest single stalls: swap 6.16 s (win32, render thread on, lounge), 1.92 s (menu), 0.96 s (entrance); `glBufferData(GL_ARRAY_BUFFER, 16,764 bytes, GL_DYNAMIC_DRAW)` 1.71 s (Linux corridor); one
7.7 s frame in the idle tail of the `day` run (after its route had ended) was 7.67 s of game-thread CPU inside one GL sync / blit / clear call: a driver or OS event, noted, not explained.
Where the game's own CPU shows (the `rest` column), it is at the starts of loads and at the screenshot steps of the routes, 30-80 ms.

### 0.4 Causes ranked by what they cost the worst frames, and fixes

| # | cause | worst-frame cost | evidence | fix (user-visible effect) | risk / guard |
|---|---|---|---|---|---|
| 1 | **the present blocks in the driver** when the GPU is shared (`SDL_GL_SwapWindow`; with the render thread on, the game thread then waits for the fence: depth 1) | 50 ms-6 s; 60-100% of the >50 ms frames on win32 (fight 6 of 10, `day` route 4 of 9, camp menu 84%, lounge 91%, entrance 100%) | 0.3; r = 0.61 with the GPU load of the machine; 26 long frames of 3000 at a 24% GPU load, 65-254 at 61-67% | (a) render-thread queue depth 2 (`P4PC_RENDER_THREAD_DEPTH=2`: one more frame of latency, a 33 ms stall is absorbed) and a bounded wait that skips the fence when it is late instead of stalling the game thread; (b) `video.vsync=0` where the display runs 60 Hz+ (the game is paced by its own clock, the blank wait only adds a way to block); (c) fewer, cheaper GPU frames (the entrance's 0.5 ms of GPU time is what a busy GPU makes 100 ms): GPU skinning, fewer draws | none for the game state; pixels identical; guard: the interleaved A/B below + `render_smoke` |
| 2 | **per-frame `glBufferData` of dynamic skinned meshes** (`skin_upload`: every skinned draw reallocates its vertex buffer, 12-58 KB, orphaning it each frame) | 0.4-1.7 s on Mesa/radeonsi, in bursts when the iGPU is busy | Linux corridor: 10 frames over 200 ms in 1 of 2 default runs, 0 in 2 of 2 GPU-skin runs (n=2 each) | **GPU skinning on by default** (`P4PC_GPU_SKIN=1`: only the bone palette travels, one small UBO) and a **persistent mapped ring** (GL 4.4 / `EXT_buffer_storage`) for the rest of the per-draw uploads (Im2D, clip, effects: `glBufferData` per draw today); the earlier "ring + `glBufferSubData` showed no gain" (`p4gl_gl.c`) was measured on means, not on tails | GPU skin: pixels differ by 1-2 levels in a few pixels (an earlier batch: ng 29/49 captures, 1-94 px of 286,720): the maintainer's call; ring: pixel-identical, guard `shots_cmp.py` ng/tart/a1b 49+33+81 captures |
| 3 | **audio streams refill from the game thread** | drop-outs up to 2.4 s (`audio stream gap` 3-58 per run on win32) | `p4diag` lines of the runs | feed the ADX streams from their own thread with a deeper queue (the decode already runs on a worker in the movie path); keep the refill deterministic (same bytes, same order): audio sha256 identical | medium (the stream state is game-visible through `sceCd`); guard: audio sha256 of ng/a1b/tart |
| 4 | **area loads and battle starts**: texture conversion + upload + heap on the game thread | 30-80 ms frames at the load flips (`rest` of the `day`/`visit` routes); on the instruction side not a spike (p99.9 3.5 M) so it is waiting, not computing | 0.3 | spread the RGBA8 conversion over the I/O worker (already used for the read), upload in slices of a few hundred KB per frame, pre-compile the program variants at the first draw of a scene (`P4PC_ATOMIC_VARIANTS`: 128 combinations, compiled lazily) | low; guard: pixels |
| 5 | **real-time pacing quantization** (`P4PC_PACING=carry`, the player default: a frame that needs up to two 60 Hz ticks still flips every two; more than that takes three, 50 ms) | each frame over 33.3 ms of work costs a whole extra tick (16.7 ms) on top of its stall | `cadence` of `flipstats.py`, win32 lounge: 1 / 2840 / 129 / 30 flips of 1 / 2 / 3 / 4+ ticks | none beyond 1-4 (it is the cadence the game has) | - |
| 6 | the game's own CPU | none: p99.9 3.5 M instructions (excluding screenshots) | `perfflips.py` | not needed on a PC; section 5 is where it matters | - |

**The interleaved A/B of the present-stall fixes (1a, 1b): inconclusive, and why.** Scene `e-short` (the Tartarus entrance, `tools/p3/routes/bench/e-short.route`: 1500-flip windows = 50 s), win32, real time, four configurations made
in turn, twice (`rt0` render thread off, `rt1` on, `rt1v0` on + `P4PC_VSYNC=0`, `rt1d2` on + `P4PC_RENDER_THREAD_DEPTH=2`), the machine's GPU load read from `loadmon.csv`:

| rep | config | made at | machine GPU load (mean, max) | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | rt0 | 02:56:23 | 26% (61%) | 29.9 | 33.3 | 33.8 | 34.3 | 50.5 | 50.7 | 33 | 5 | 0 |
| 1 | rt1 | 02:58:41 | 32% (51%) | 29.9 | 33.3 | 33.8 | 34.3 | 72.0 | 93.1 | 38 | 6 | 0 |
| 1 | rt1v0 | 03:00:56 | 30% (48%) | 29.9 | 33.3 | 33.8 | 34.2 | 68.4 | 120.5 | 25 | 4 | 1 |
| 1 | rt1d2 | 03:03:10 | 24% (61%) | 29.9 | 33.3 | 33.8 | 34.1 | 81.6 | 108.1 | 26 | 3 | 1 |
| 2 | rt0 | 03:05:25 | 26% (72%) | 29.9 | 33.3 | 33.8 | 34.2 | 50.7 | 89.4 | 24 | 4 | 0 |
| 2 | rt1 | 03:07:39 | 27% (94%) | 29.9 | 33.3 | 33.8 | 34.3 | 50.7 | 71.7 | 28 | 3 | 0 |
| 2 | rt1v0 | 03:09:53 | 35% (93%) | 30.0 | 33.3 | 33.8 | 34.0 | 52.2 | 63.9 | 18 | 2 | 0 |
| 2 | rt1d2 | 03:12:09 | 29% (86%) | 29.8 | 33.3 | 33.8 | 49.9 | 50.5 | 103.3 | 32 | 12 | 1 |

At the GPU load of these runs (24-35% on average, bursts to 94%) **the four configurations are the same within the noise** (p99 34.0-34.3 ms in seven of eight, 49.9 in the last; 2-12 frames over 50 ms of 1500): the stall bursts of
section 0.3 did not fall into these 8 x 50 s (they come in bursts: six consecutive frames, flips 4,598-4,603 of the entrance run, took 2.6 s together). So **1a and 1b are proposals, not measured wins**: ranking them needs several windows of each at a GPU load of 60% or more (below). The data does show what the stall regime looks like (`gpucorr.py`: 0.15-0.3% of frames over 50 ms at a GPU load under 45%, 2.15% at 45% or more over 198 buckets; episodic: a repeat of the entrance and menu runs had 19 and 21 frames over 50 ms of 3000 against 287 and 181 the first time, at a higher GPU load) and that the render thread's presence alone (`rt1` against `rt0`, rows above) does not remove it: the lounge with the thread on at a 59% GPU load had a 6.2 s swap.

**The quiet-machine repeat (nothing else of mine running; the entrance, 3000-flip windows, render thread off / on, twice, 03:33-03:47)**:

| rep | config | made at | machine GPU load mean (max) | CPU load | flips/s | p50 | p95 | p99 | p99.9 | max | >34 ms | >50 | >100 | >200 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | rt0 | 03:33:01 | 24% (96%) | 37% | 29.8 | 33.3 | 33.8 | 49.9 | 50.5 | 84.5 | 58 | 26 | 0 | 0 |
| 1 | rt1 | 03:36:13 | 61% (100%) | 41% | 24.6 | 33.4 | 66.4 | 174.2 | 744.0 | 1704.5 | 404 | 254 | 73 | 23 |
| 2 | rt0 | 03:39:59 | 67% (100%) | 50% | 25.3 | 33.4 | 51.0 | 131.0 | 481.7 | 2692.2 | 402 | 224 | 57 | 14 |
| 2 | rt1 | 03:43:37 | 61% (100%) | 41% | 27.9 | 33.3 | 34.1 | 83.6 | 433.6 | 1595.2 | 168 | 65 | 20 | 7 |

With the machine's other load at 61-67% GPU (the runs made at 03:36-03:47) the stalls were back whatever the configuration: 224 frames over 50 ms with the render thread off, 254 and 65 with it on (max 2.7 s / 1.7 s / 1.6 s); at a 24% load 26. **The render thread does not
remove the stalls (it moves the swap off the game thread, but at depth 1 the game thread waits for the thread's previous frame: `render_thread.md`); the A/B cannot rank 1a / 1b either, because the GPU load differed between the runs more than the configurations did.** What the five groups of runs agree on:
the long frames track the machine's GPU load, they are the driver's calls (stall split 0.3), and no configuration tried so far makes them go away.

**To settle it in the maintainer's own session** (visible window, render thread on, his display's vsync; nothing to build): play five minutes of the places where he sees drops with `P4PC_FLIP_TRACE=%TEMP%\flips.csv P4PC_GL_HITCH_TRACE=%TEMP%\gl.csv`
(plus `P4PC_PROFILE_SPANS=1 P4PC_PROFILE_SPANS_SLOW_US=500` for the heap / file spans) set in the shell that starts the game, and run `python tools/p3/perf/stallsplit.py flips.csv --gl gl.csv --window 700,999999 --label owner` and
`spikes.py --realtime --min-ms 50`: the first prints how many of his long frames are swap / upload stalls and how many are the game; the second names each one. The player's own `p4diag: perf` lines (p50 / p95 / p99 / max per 10 s, `cad=`) are already
in `p4pc.log`.

---

## 1. Method (what was measured and why it can be trusted)

* **Frame times**: `P4PC_FLIP_TRACE` (new, dev-only): one row per flip, real-time and under `P4PC_TURBO`, same clock as the `PROF-SPAN` records; `flipstats.py` / `tabulate.py` (p50...max, cadence); `spikes.py` /
  `stallsplit.py` lay the heap / file / audio spans (`P4PC_PROFILE_SPANS=1`, records of 0.5 ms or more) and the GL hitch trace (`P4PC_GL_HITCH_TRACE`) over each slow frame. On Windows the thread CPU is the 15.6 ms tick;
  `cyc`/`tsc` columns (`QueryThreadCycleTime`, `RDTSC`) give the real share in the builds that have them. On Linux the GL trace is on SDL's `CLOCK_MONOTONIC_RAW`, the rest on `CLOCK_MONOTONIC`: the 29.84 s
  offset of <picture-host> was read from the host (`clock_gettime` both, drift 6 ppm) and applied.
* **CPU work**: `perf record -e instructions:u -e cycles:u` of the game thread (<shared-host>, an AMD server host; `perfrec.sh` beside `rrun.sh`), resolved with `llvm-symbolizer --inlines` on the exact binary (`-g1` line tables: a pc inside an
  inlined helper counts for the helper); 3000-frame windows of the bench routes (`P4PC_TURBO=1`, every frame drawn by llvmpipe: its instructions are the "GL driver" row, not the game's). Categories by
  the rules in `tools/p3/perf/profcat.py` (source path of the outermost function: `decomp/src` = game, `p4rw`/`rwclean` = RenderWare, `src/render` = renderer; names for skinning; helper frames first).
  Cycles and IPC come from the same record. "Game-owned" = outside the GL driver and the system libraries.
* **EE float rules**: a `-DP4_EE_COUNT=ON` build counts every call of the EE adder / divider / square root and how often the EE result differs from the host's plain round-toward-zero unit
  (`src/platform/ee_float.c`, off by default); the **native-float experiment** is a build with the adds of the mirror left native (`-DP4_EE_FLOAT_OPS=div,sqrt`; `-DP4_EE_FLOAT=OFF` does not build: the mirror renames `sqrtf`).
* **Neutrality** of the instrumentation, measured: Linux i386 builds of unmodified `origin/main` (`base`), of the instrumented tree with the trace off (`lx`, no switch) and on (`P4PC_FLIP_TRACE`), and of the
  counting build (`-DP4_EE_COUNT=ON`) all run `newgame-4-18-exit.route` (<shared-host>, `P4PC_TURBO=2`) to **74 steps, `exit 0`, last flip 53,529, largest flip difference 0 (`compare.py`), and the same audio sha256
  `e261520cc756c217...` (343,959,616 bytes)** (`runs/remote-oh1-cmp-ng-{base,lx,lxnotrace,lxc}.*`). The same route on the build with native adds (`lxa`): 51 steps, `FAIL line 76 (step 51): TIMEOUT: spam cross every=40 until choice_ready`, last flip 21,363,
  audio `eabc007f...`. No compiler flag changed (the profile resolves inlined helpers from the shipping build's `-g1` line tables), so no "called-once" neutrality proof was needed.

---

## 2. The census (game thread, instructions per frame in millions, Linux i386 `-O2 -g1`, Zen 5)

| category | lounge | camp menu | Tartarus entrance | Thebel corridor | fight (wheel) |
|---|---|---|---|---|---|
| skinning / transforms (CPU: `p4gl_skin_verts_simd`, `skin_upload`, anim slerp, matrix invert) | 0.557 (20%) | 0.558 (20%) | 0.691 (23%) | 1.067 (34%) | 2.091 (41%) |
| EE float wrappers (`p4pc_ee_add/sub/div/sqrt` and their helpers) | 0.552 (20%) | 0.567 (20%) | 1.071 (36%) | 0.885 (28%) | 1.154 (23%) |
| rendering, the port's (p4gl: near-plane clip, triangle gather, uniforms, Im2D) | 0.919 (33%) | 0.924 (33%) | 0.388 (13%) | 0.351 (11%) | 0.657 (13%) |
| sound (mixer, ADX; on the game thread only in flat-out runs) | 0.385 (14%) | 0.387 (14%) | 0.379 (13%) | 0.435 (14%) | 0.379 (7%) |
| VU0 emulation (`rwcVu0MatrixProduct`, `p4_vu0_*`) | 0.096 (3%) | 0.088 (3%) | 0.146 (5%) | 0.075 (2%) | 0.415 (8%) |
| kernel / threads / IOP (`kt_*`, timers, semaphores, disc) | 0.118 (4%) | 0.114 (4%) | 0.095 (3%) | 0.075 (2%) | 0.156 (3%) |
| RenderWare library (the P4 library + clean layer, non-skin) | 0.065 (2%) | 0.063 (2%) | 0.088 (3%) | 0.051 (2%) | 0.129 (3%) |
| **game logic proper** (`decomp/src`: battle, field, events, menus) | 0.042 (2%) | 0.040 (1%) | 0.039 (1%) | 0.144 (5%) | 0.043 (1%) |
| game graphics code (decomp effects / models) | 0.008 | 0.008 | 0.009 | 0.011 | 0.015 |
| other port code (capture encoder, input script) | 0.006 | 0.049 | 0.071 | 0.037 | 0.040 |
| heap (`ee_heap`, `kernel_heap`: the allocator's own code) | 0.002 | 0.002 | 0.001 | 0.001 | 0.001 |
| address translation | **0** (identity on i386: `P4_G2H` is a cast) | 0 | 0 | 0 | 0 |
| **game-owned total** | **2.75** | **2.80** | **2.98** | **3.13** | **5.08** |
| GL driver and libraries in the game thread (llvmpipe, here) | 13.2 | 13.2 | 16.1 | 14.2 | 25.5 |
| IPC of the game thread | 1.39 | 1.49 | 1.17 | 1.09 | 1.22 |

**Run-to-run spread of the table above (an open question, stated rather than hidden).** The corridor and the fight reproduce within 5% across their variant runs (corridor 3.13 against 3.19 / 3.20 / 3.14 M with near-plane off, heap zero off and auto-init off; fight 5.08 against 4.86-5.16);
the idle **lounge and menu were recorded twice** and the second recording is lower: **1.83 and 1.85 M game-owned** (EE float 0.19, kernel 0.04, game logic 0.011 M) against 2.75 and 2.80 here, and the entrance's variant runs (GPU skin, near-plane off: the
changed categories apart) are 15-25% lower in EE float than its first recording (1.07 against 0.84-0.91 M). The game thread's CPU per frame in the flip traces moved too (lounge 3.36 against 2.74 ms), and the frame counts in the window are equal, so
it is not a window error. My first suspect is the flat-out virtual clock (ticks per flip depend on the host's speed: `cad=` says 1-tick flips in most of these frames, 2-tick in the fight) but I did not test it. **The tables use the larger
recording** (conservative for the budget); the lower one would move the idle scenes' old-3DS figures from 113-116% to 75%. Everything that follows is a share or a difference inside one recording, which the spread does not touch.

Over a real route (`visit`: a floor and two fights, 4,810 frames, perf period 50k): game-owned **median 1.45 M, p95 2.65, p99 3.05, p99.9 3.45 M per frame; max 9.3 M (a screenshot's PNG encoding)**; `day` (a day change, 45,320 frames, median 0.75 M,
p99 1.4 M, max 12.4 M: one flip with 9.95 M in EE float wrappers, not identified further).

Reading it: **the game's own logic is 1-5% of the game thread in every scene by instructions (3-5% by cycles: its IPC is 0.4-0.8 against 1.2-1.7 for the rest, it chases pointers)**; the cost is the *machinery around it*: CPU skinning
(20-41%), the EE float rule (20-36%), the renderer's own passes (11-33%), sound mixing, the VU0 model. Address translation is zero on i386 and 10-14% of the game-owned time on the x64 build (below).

**Windows cross-check (the in-game sampler, `P4PC_PROFILE=1500`, flat out, wall-time samples of the game thread, the same category rules; `profcat.py`; 3000-frame windows of the corridor and the fight)**: share of the game-owned samples
(the other 71-80% of the samples are the NVIDIA driver, `win32u.dll`, `nvoglv*.dll`, because with the render thread off every GL call runs on the game thread):

| category | win32 corridor / fight | **win64** corridor / fight | Linux i386 instructions, corridor / fight |
|---|---|---|---|
| skinning / transforms (CPU) | 25% / 33% | 18% / 22% | 34% / 41% |
| EE float wrappers | 26% / 21% | 13% / 13% | 28% / 23% |
| rendering (p4gl) | 14% / 19% | 11% / 14% | 11% / 13% |
| **address translation** (`p4_g2h` / `p4_h2g` inlined: 135 / 103 samples; the function-pointer table: `p4_fn_for_site`, `fwd_find`, `adapter_index`, `sig_parse`: 94 / 102) | **0** / **0** | **14%** / **10%** | 0 / 0 |
| sound | 8% / 6% | 6% / 6% | 14% / 7% |
| VU0 | 5% / 6% | 3% / 7% | 2% / 8% |
| game logic (decomp) | 6% / 3% | 11% / 7% | 5% / 1% |
| kernel / threads | 5% / 4% | 3% / 4% | 2% / 3% |

The shape matches the instruction census on both Windows builds (wall time weights slow code up: game logic is 3-7% here). **The x64 guest model costs 10-14% of the game-owned time**, half of it the inline range check and base add of
`p4_g2h` / `p4_h2g` and half the function-table machinery that adapts register ABIs for indirect calls (`p4_fn_for_site`); the win32 / Linux i386 identity model costs nothing.

**Who pays for the EE float rule** (call-graph record of the fight, `callers.py`): of the instructions in `p4pc_ee_add/sub/div/sqrt` (4.3% of everything the game thread executes, llvmpipe included),
the callers are the animation code first: `func_00415bc0` (the half-float keyframe interpolator of the RenderWare animation, `p4rw` promoted code: decodes two half-precision keyframes and blends them) 23.7% and
`p4_anim_slerp` (`rtanim_half.h`: the quaternion slerp) 17.1%, the EE libm translations of `ee_libm.c` (`func_0052d2d8`, `func_0052dc48`, `func_0052c000`, `func_0052e408`, ...) 11.0%, `CameraSync` 3.4%, the decomp's own battle and menu code under 3%; 38.7% is not
attributed (a leaf function's caller is lost by frame-pointer unwinding). The decomp's own adds are about 13% of the EE float cost (the build with the mirror's adds native, below, lost 0.15 M of 1.15 M).

---

## 3. Per category: what the exactness buys, the native alternative, the saving

Costs are the instructions per frame of section 2 (fight / lounge); "saving" is measured where a switch or build exists, estimated where it says so.

| # | shim | what it buys (bug classes, oracle) | native alternative that keeps the outputs identical | expected saving |
|---|---|---|---|---|
| 1 | **EE add/sub** (guard-bit adder; `p4pc_ee_add` on i386, the masked host add inline on x64 / AArch64) | the EE FPU's adder: positions, animation, collision, camera, scripted walks identical to retail (golden traces: 12 of 12 calls vs 3 of 12 for a truncated sum, 10 of 12 for round-to-nearest; `eefloat.h`) | **plain float adds are NOT an alternative, measured**: of 8,900-36,500 EE adds per frame, **16-21% have opposite signs and an exponent gap of 2 or more, and in 45-56% of those (7.3-11.8% of all adds) the EE result differs from the host's round-toward-zero add** (never for equal signs: 0 of 25,134 in the fight); no denormal, no exponent-255 and no flushed operand in 5 scenes. The mirror built with native adds (`lxa`) plays the New Game route **identically for 21,323 flips and 51 steps (largest flip difference 0) and then fails** at step 51 (`spam cross until choice_ready`, flip 21,363: the walk to the sign-in sheet misses its hit box). **Exact and cheaper**: the i386 build calls `p4pc_ee_add` (objdump: 8 instructions of prologue and 42 of body on the common path, plus the call and the stack-passed float result: about **65 instructions per add**); the x64 / AArch64 builds already inline a branch-free masked add (a sequence of roughly 16 instructions: estimate, not counted). Inline that sequence on i386 and on ARM (VFP: `fmrs` the operands, one table lookup for the mask, `fadds`), and add a sign-bit test in front (equal signs: 58-67% of adds, 8 instructions) | average about 12-16 instead of 65 (estimate): fight 1.15 M -> ~0.35 M (**-0.8 M, -16% of game-owned**); lounge 0.55 -> ~0.18 (-0.37 M, -13%); entrance -0.7 M (-23%); no pixel and no state change by construction (`parked/p4/tests/tests/ee_float_test.c`: hundreds of millions of operand pairs; the route proof guards it) |
| 2 | **EE div / sqrt** (round to nearest; x87 on i386/x64, integers elsewhere) | the EE divider (golden traces: nearest, x/0 = +-FLT_MAX); the host's truncating divide differs from it in **28-45% of divides** (450-1,800 divides, 50-150 square roots a frame) | keep; ~117 instructions per divide on i386 (`p4pc_ee_out_nearest`) is 0.05-0.14 M; on ARM11 the VFP in round-to-nearest around the operation (an FPSCR write each way) | none worth the risk (<=0.14 M) |
| 3 | **VU0 macro-mode model** (`p4pc_vu0` register file, `rwcVu0MatrixProduct`, `p4_vu0_madd`) | the truncating madd and the **register state the game reads afterwards** (the routines leave vf1-vf13 and ACC as retail does: "state the game sees") | a native route already exists (`rwcVuTransform` when no operand has exponent 255: host instructions, proven identical); skip storing registers nobody reads (audit with a read counter) | 0.075-0.415 M (2-8%); maybe half of it: **-0.2 M in the fight**, estimate; medium risk (a lane read later) |
| 4 | **guest address model** (guest = host pointer on i386; `base + a` with a range check on x64, and a function-table lookup per indirect call) | one address space for the retail data: u32 guest pointers in structs, disc data, saves, function tables | i386: free (identity). x64: **10-14% of the game-owned time** (the Windows cross-check of section 2: inline `p4_g2h`/`p4_h2g` about half, the function-pointer adaptation half); the flat-out CPU per frame of the two builds is within the noise of one run (x0.74-1.15). **For a 32-bit ARM target identity is not free**: 3DS code lives at 0x00100000 where the PS2 image's data is linked (retail addresses 0x00100000-0x02000000), the scratchpad / EE register windows (0x70000000, 0x10000000) do not exist: a link-time bias of the mirror's data (+C) with the literal audit (`check_literals`, `p3_literals.tsv`) retargeting every retail-address literal | 0 on 32-bit PC; for ARM: bias at link time, cost 0 per access; the work is the literal pass and the disc-data pointers |
| 5 | **EE kernel: threads, semaphores, alarms, IOP RPC** (`kt_*`: coroutines on one host thread, a virtual 60 Hz clock) | the scheduling order and the time between events: every route's flip numbers (the proof matrix is flip-identical across targets) | none that keeps the order; it is 2-4% | 0.075-0.16 M: **keep** |
| 6 | **heap zero + auto-init zero** (`P4PC_HEAP_ZERO` default on, `-ftrivial-auto-var-init=zero` on the mirror) | classes 22, 25, 26: stale heap / stack words steered fights and Shuffle Time on win64; Linux = win32 = win64 over the 32-route story set only with it | none needed: **measured cost is nothing**: fight game-owned 5.08 M (default) vs 5.16 (`P4PC_HEAP_ZERO=0`) vs 5.12 (`-DP3_AUTO_INIT=none`); the libc line (memset) 5.35 vs 5.33 M, equal | 0 per frame: **keep both defaults** (per load: every allocation is zeroed, bytes x the target's memset speed: a few MB per area load, an estimate of ~0.1 s per 10 MB on a 3DS: spread it, do not drop it) |
| 7 | **CPU skinning and the transforms VU1 did** (`skin_upload`: blend, `p4gl_skin_verts_simd`; animation slerp) | the EE's truncating arithmetic in the vertex blend (the GPU's blend rounds to nearest, possibly fused: a pixel on a triangle edge changes sides) | **GPU skinning** (exists, default off): the vertex shader blends; only the bone palette is uploaded | measured (`P4PC_GPU_SKIN=1`, same build): skinning category fight **2.09 -> 0.575 M, game-owned 5.08 -> 3.65 (-28%)**; corridor 1.07 -> 0.40 (game-owned 3.13 -> 2.69, -14%); entrance 0.69 -> 0.21; lounge 0.38 -> 0.20; pixels differ by <= 2 levels in few pixels, state and audio identical |
| 8 | **GS-style rendering** (DATE rectangle, the exact ZF blend, near-plane clipping, GL state caching) | pixels closer to retail (ZF blend: +0.35 vs +1.3 level of bias against retail frames) | capability flags: each is a switch today; near-plane clipping off (`P4PC_NEARPLANE=0`): p4gl **0.715 -> 0.137 M in the lounge (-0.58), 0.388 -> 0.163 in the entrance, 0.657 -> 0.430 in the fight (game-owned -4%), nothing in the corridor** (no polygon crosses the plane); `P4PC_DATE_RECT=0` and `P4PC_GS_BLEND_IM2D_ZF=0`: no CPU saving (0.689 / 0.679 M p4gl against 0.657); the PICA200 / a PSP GPU clips in hardware | 0.22-0.58 M where the camera is close to geometry, 0 elsewhere |
| 9 | **sound**: software mixer + ADX decode on the CPU | the mixer is port code (`p4snd`), bit-stable since class 21 | on a 3DS the DSP mixes; ADX decode on the second core | 0.38 M (7-14%) leaves the game thread (it is on the audio thread in real-time play already) |

---

## 4. The native-float question, answered (the maintainer's "native float where the EE rule never triggers")

The rule triggers constantly (section 3, row 1): the counting build (`-DP4_EE_COUNT=ON`, `eecount.py`) over the five bench scenes: **8,862 / 8,874 / 36,519 / 21,759 / 25,134 EE adds+subs per frame
(lounge / menu / entrance / corridor / fight), 16.3 / 16.4 / 16.5 / 19.9 / 21.1% with opposite signs and an exponent gap >= 2, and 7.3 / 7.4 / 8.4 / 9.2 / 11.8% of all adds where the EE result differs from the plain
round-toward-zero add**; divides 453 / 454 / 1,248 / 1,807 / 1,038 per frame, 28 / 28 / 39 / 37 / 45% of them differing from the host's truncating divide; square roots 51-151 a frame, 15-46% differing. Divide by zero, negative
square roots, denormal and exponent-255 operands: **0** in these scenes. So **no float rule is dead on our routes except the denormal / infinity / divide-by-zero clamps** (those cost one test each and cannot be dropped without a
proof beyond five scenes); the adder rule is live in 1 add of 9. What is cheap instead is the *implementation*: a sign test in front of the masked add (row 1).

---

## 5. A CPU budget for ARM11-class hardware (33.3 ms per frame; estimates with stated assumptions)

* **Old 3DS**: ARM1176 at 268 MHz = 8.9 M cycles per frame per core; **New 3DS**: 804 MHz = 26.8 M (L2 2 MB). PSP (Allegrex 333 MHz, single core): 11.1 M.
* **Conversion (assumption, not measured)**: cycles = x86 instructions x 1.15 (ARMv6 against i386 code: more registers, no memory operands, explicit VFP loads) / IPC with IPC 0.45 (old 3DS: in-order, 16 KB L1, no L2, FCRAM
  latency), 0.6 (new 3DS), 0.5 (PSP). Zen 5 ran this code at IPC 1.1-1.5.
* **Leave for the system**: 30% of a core (OS services, GPU command submission, input, I/O): the game thread may use 70%.

| scene | measured game-owned (M instr) | old 3DS cycles / 70% budget (6.2 M) | new 3DS cycles / 70% budget (18.8 M) |
|---|---|---|---|
| lounge | 2.75 | 7.0 M: **113%** | 5.3 M: 28% |
| camp menu | 2.80 | 7.2 M: 116% | 5.4 M: 29% |
| Tartarus entrance | 2.98 | 7.6 M: 123% | 5.7 M: 30% |
| Thebel corridor | 3.13 | 8.0 M: 129% | 6.0 M: 32% |
| fight (wheel) | 5.08 | 13.0 M: **210%** | 9.7 M: 52% |
| after the lean changes of section 6 (fight; estimate: skin -1.52, near-plane -0.22, inlined EE add -0.8, sound to DSP -0.38, VU0 half -0.2) | ~1.96 | 5.0 M: 81% | 3.7 M: 20% |
| after them (lounge, first recording; estimate: skin -0.27, EE -0.39, sound -0.39, near-plane -0.5) | ~1.2 | 3.1 M: 50% | 2.3 M: 12% |
| worst frame measured in a route (9.3 M, a screenshot: not in a player run; next: 3.5 M) | 3.5 | 9.0 M: 145% | 6.7 M: 36% |

**Reading**: the current game thread fits a New 3DS today with room (28-52% of the budget) *if the GL driver's work is replaced by the 3DS GPU's command lists, which this table does not price*;
an old 3DS or a PSP needs the section-6 changes just for the idle scenes and has little room for effects. The target is **<= 2 M x86-equivalent instructions per frame at p99** (old 3DS: 5.1 M cycles = 57% of the core, 82% of the 70% budget; new 3DS: 20%).
Memory is the other wall: the guest block is 64 MB (32 MB PS2 RAM + 32 MB the port owns), more than an old 3DS (64 MB app memory) can give.

---

## 6. The changes, in order (risk, guard, lean profile vs default)

"Guard" names the test that must be identical: **matrix** = the proof routes' flips, state lines and audio sha256 (`tools/p3/matrix.py`, `newgame-4-18-exit` first, Linux = win32 = win64); **oracle** = `docs/p3/ORACLE.md`
TTY and state comparison against the retail game; **pixels** = `tools/p3/shots_cmp.py` captures of ng / a1b / tart (49 + 81 + 33).

| order | change | saves (measured / estimate) | risk | guard | profile |
|---|---|---|---|---|---|
| 1 | **inline the masked EE add on every target, with a sign-bit test in front** (`tools/ee_float_cc.py` `addhw`; today only x64 / AArch64 inline it, i386 calls `p4pc_ee_add`; ARM11 needs the VFP form) | ~0.8 M fight, ~0.37 lounge, ~0.7 entrance (-13-23% of game-owned; estimate from the instruction counts) | low: exact by construction; the guard-bit rule differs only for opposite signs | `parked/p4/tests/tests/ee_float_test.c` and `ee_libm_test.c` (they compare generated code with `p4pc_ee_add_bits` on hundreds of millions of operand pairs) on the new sequence; **matrix**; `P4PC_EE_ADD_HW=check` over a whole route; `-DP4_EE_COUNT` shows 0 mismatches | **default and lean** |
| 2 | **hand-exact fast paths of the animation hot spots** (`p4_anim_slerp`, `func_00415bc0`: ~41% of the helper's instructions; the EE libm sin/cos/atan2 ~11%): same operations, no per-add call | the rest of the EE float cost, 0.1-0.3 M | medium (a transcription of retail's float order) | **matrix**; **oracle** (positions of animated units); the golden traces of `RtQuatConvertFromMatrix`-class functions | default and lean |
| 3 | **GPU skinning on** | -1.52 M fight (-28%, measured), -0.67 corridor (-14%, measured), -0.2..-0.5 lounge and entrance (measured skinning category); removes the 0.4-1.7 s `glBufferData` stalls (cause 2) | low for state (identical); pixels move by <= 2 levels in few pixels | **pixels** (a documented difference, maintainer's decision), matrix, audio | **default and lean: ON (done, an earlier batch 12/8, section 9)** |
| 4 | **render-thread depth 2 + a late-fence skip + `video.vsync` policy**, after the A/B (section 0) | unproven: the A/B and the quiet-machine repeat found no configuration that removes the stalls (0.4); a deeper queue can only absorb a stall shorter than the frames it holds (33-100 ms), not the 0.5-2.7 s ones | low | several windows of each configuration at a GPU load of 60% or more; no state or pixel change | **default, if it measures** |
| 5 | **streaming buffers**: persistent mapped ring for Im2D / clip / effect uploads instead of `glBufferData` per draw | the remaining driver stalls; per-frame upload bytes | low | **pixels** identical | **default and lean: done for the skinned, clipped, palette and ordinary Im2D uploads (an earlier batch 12/8, section 9)** |
| 6 | **audio stream refill on its own thread** | audio drop-outs (cause 3) | medium | audio sha256 of ng / a1b / tart | default. **Status (12/8): not done, and why in section 8.2**: the refill cannot move off the game thread without moving the decoder's state (game-visible), and a lookahead of what the decoder has finished adds nothing the game does not hand over right after a stall (measured); a shadow decoder of the input ring is the one thing that would, designed there, not built. |
| 7 | **near-plane clipping off in the lean build** (the GPU clips) | -0.22 M fight, -0.58 lounge, -0.22 entrance, 0 corridor (measured p4gl category) | pixels differ where a polygon crosses the plane (the clipping is a retail-faithfulness fix, public issue 19) | pixels; the default keeps it | **lean only** |
| 8 | **VU0: native route always where provable; no register-file stores nobody reads** (audit with a per-register read counter over the routes) | ~0.2 M fight | medium (a leftover lane read by later code) | matrix; oracle; a counting build over the story set (0 reads of a dropped store) | default after the audit; lean. **Status (12/8): done, default** (`config/rwclean/port/rwc_vu0.c`, section 8.1): the matrix product 432 -> 219 instructions, a point 242 -> 116 (`perf stat`, Linux i386); 41 routes, 1.16 G provider calls, 0 reads of any dropped lane that matter. |
| 9 | **sound off the game thread** (DSP) | 0.38 M | target-specific | audio sha256 on PC; not applicable | **lean (target)** |
| 10 | **link-time bias for 32-bit ARM** (guest address = host address - C; the literal pass retargets retail-address literals; the hardware windows become variables) | makes the identity model usable on a 3DS / PSP; 0 instructions per access | high (the literal pass, the pointers inside disc data) | matrix on a Linux i386 build linked at a shifted base (a proof without hardware); `check_literals` | lean target |
| 11 | **keep**: heap zero, auto-init zero (cost 0, measured), the kernel model (2-4%), div/sqrt rounding, denormal clamps, the VU0 lane state until row 8's audit | - | - | - | all |

### Status of rows 1 and 2 (2026-12-08)

**Row 1: done on every target that has a float unit in the EE mode, without the sign test the plan asked for on x86.** `tools/ee_float_cc.py` mode `addhw` writes the host adder at every `fadd` / `fsub` of the mirror, the port natives, **the P4 library and the clean layer** (those two were `div,sqrt,add`: out-of-line calls, on x64 too; `P4_EE_FLOAT_OPS` rules all five launchers now) on i386, win32, x86-64, win64 and AArch64; 32-bit ARM with VFP has its form (an integer AND of the mask instead of the vector one), built and run under qemu only. Per add: the masked add of the x64 build for every pair (one table, the index from `and` / `sub` / `sar` of the exponent fields; exact for equal signs too), **one test of the sum** for exponent 255 (round toward zero never overflows to Inf, so only an exponent-255 operand makes one) and one cold block for it (`p4pc_ee_add_slow_bits`, the integer adder, preserve_all on x86-64 / AArch64; on 32-bit x86 an inline asm to a thunk that saves xmm0-7, so no site spills). **The sign test** (xor, branch; equal signs take the plain add) was built first and kept in the first three versions; the always-masked build (`addhwm`) was then measured against it on the same four scenes: in the EE float frames the profile names (the P4 library's inlined adders) the masked-only build has **5-23% fewer instructions and 5-45% fewer cycles** (fight 0.388 vs 0.417 / 0.430 M instructions per frame in the wrapper category, 0.489 vs 0.511 / 0.520 M cycles; entrance 0.308 vs 0.346 / 0.353 and 0.420 vs 0.492 / 0.509; corridor 0.227 vs 0.234 / 0.245 and 0.376 vs 0.463 / 0.428; lounge 0.061 vs 0.071 / 0.079 and 0.125 vs 0.178 / 0.185; one run against two), the whole EE-affected totals agree within the 5% two runs of one build differ by, and its `.text` is 7.79 MB against 8.10 MB, so **x86 and AArch64 go without the test**; 32-bit ARM, where every mask goes through the integer unit, keeps it (not measured), and `addhws` / `addhwm` force either. The first version (a cold block in each way, the slow call through the stack) had grown `.text` of the Linux binary by 41% (6.74 -> 9.49 MB over 16.9 thousand add sites); the shipped one is +15.5% (7.79 MB). The `P4PC_EE_ADD_HW` and `P4PC_EE_ROUNDING=near` switches reach only the port natives' own calls now (docs/porting.md "Add and subtract inline").

*Proof (all numbers from `<evidence>/` and the matrix evidence directories named):*

| guard | what | result |
|---|---|---|
| operand pairs | `tools/p3/tests/ee_add_inline.sh`: the launcher-compiled `a + b` / `a - b` (and literals, `a + a`, `a - a`, madd / msub / chain shapes, a loop) against `p4pc_ee_add_bits`, every exponent pair x 11 mantissa patterns x 4 sign pairs, every distance in both orders, six kinds of random operands, near-cancelling pairs | **365,597,384 results per target** on Linux i386, Linux x86-64, win32 and win64 (the last two under Wine), two flavours of the unit each, AArch64 and ARM VFP under qemu-user: **0 differences**; at `--scale 8` **2,480,706,184 results** on lx, x64, w32, w64: 0; a wrong table index (`--neg`) is caught at once (2.3 million differences) |
| libm | `tools/p3/tests/ee_libm_p3_test.c` = the parked `ee_libm_test.c` with P3 addresses (twinmap.tsv): `ee_libm.c` through the launcher, one FNV hash per function over a fixed sweep (sinf, cosf, tanf, atanf, atan2f, floorf, sqrtf) | the hashes recorded from the P4 Linux build (`9ca08c3c 6e67e9a4 0d7de3d0 446e72f8 67f84cbc ea3ac7a6 bdbdb8bc`) on lx, x64, w32, w64 and a64 (qemu): rc 0 |
| every add of whole routes | `-DP4_EE_FLOAT_OPS=div,sqrt,addhwchk` (every sum compared with the integer adder, a trap on a difference; 15,828 checked sites in the Linux binary): `matrix.sh --bin` | lx: ng (53,529 flips), visit, bt (76,593), sl66 (71,109), guard, jun, tga, hall, mono (140,365): `MATRIX PASS`, 0 TRAP (`matrix/20261208-134216-6be65aa`); w32 (Wine): the same minus mono: PASS (`matrix/20261208-135451-6be65aa`) |
| `-DP4_EE_COUNT=ON` with `addhwchk` | `add_checked` / `add_check_bad` in the `p4pc ee_count:` lines (`batch/count/`) | **0 mismatches** in 50.5 M (lounge), 147.5 M (fight), 112.6 M (corridor), 167.0 M (entrance) and 696.8 M (New Game -> 4/18) checked adds |
| proof matrix | `matrix.sh --set story,facility` against `origin/main`, three targets | the first sequence (`560865e`): **`MATRIX PASS`: 41 routes x lx, w32, w64, 123 of 123 runs, vs control: identical** (flips, state lines, audio sha256; `matrix/20261208-121639-560865e-vs-f1b3a77`). **The final tree (`d0239b5`, the docs-only commits after it change no code) rebased onto `origin/main` `cdf4e7c`, i.e. together with an earlier batch's GPU skinning default and streaming ring and an earlier batch's VU0 variant, `--set story,facility,pictures`, against a control of `cdf4e7c`: `MATRIX PASS`: 42 routes x lx, w32, w64, 124 of 124 runs, 0 TRAP, cross-target identical (largest flip difference 0, state lines and audio equal), vs control identical (steps, flips, state lines, audio sha256 of every route) and the 7 shots of `pic1` identical to the control's pixel for pixel** (5,559 s; `matrix/20261208-165330-d0239b5-vs-cdf4e7c`) |
| guest RAM | `P4PC_DUMP_RAM` of the control's and the new Linux binary, two runs of each, outside the words two runs of one build disagree on and outside host-pointer pairs | New Game -> 4/18 at flips 12,000 / 26,000 / 40,000 / 53,000: **0 words** of 8.1 million; the Tartarus visit at 1,500 / 3,500 / 5,300: 0, 1 (a stale table field, equal again at 5,300), 0 (`batch/ramcmp-results.txt`) |

*The oracle and the golden traces were not re-run*: nothing here changes what the game computes (the matrix and the RAM dumps equal the control's), so the retail comparisons of `docs/p3/ORACLE.md` keep their results, and the reference of every test above, `p4pc_ee_add_bits`, is the adder that matched the golden calls (12 of 12, `eefloat.h`).

*Instructions and cycles per frame* (perf on <shared-host>, the bench scenes of section 2, flat out with draws, game thread, 3,000-frame windows, `perfcat.py`; control = `origin/main` `f1b3a77` `lx`, new = the final tree's `lx`, the two games run **side by side at the same time** on the host, which the other users' matrices kept loaded (IPC 0.9 here against 1.2 in an earlier batch's runs); **M per frame**; "EE-affected" = every category but the GL driver, libc, `p4gl`, SDL, sound, kernel and other port code, which move 5-10% between two runs of one build with the renderer's work):

| scene | EE float wrapper category | EE-affected instructions | game-owned instructions | EE-affected cycles | game-owned cycles |
|---|---|---|---|---|---|
| lounge | 0.174 -> 0.057 | 0.650 -> 0.493 (**-24%**) | 1.716 -> 1.500 (-13%) | 0.735 -> 0.751 (+2%) | 1.809 -> 1.820 (+1%) |
| Tartarus entrance | 0.742 -> 0.267 | 1.521 -> 1.092 (**-28%**) | 2.526 -> 2.076 (-18%) | 1.583 -> 1.465 (-7%) | 2.843 -> 2.732 (-4%) |
| Thebel corridor | 0.711 -> 0.171 | 2.090 -> 1.428 (**-32%**) | 3.199 -> 2.656 (-17%) | 1.791 -> 1.806 (+1%) | 3.109 -> 3.370 (+8%) |
| fight (wheel) | 1.097 -> 0.416 | 3.935 -> 3.076 (**-22%**) | 6.209 -> 5.363 (-14%) | 3.350 -> 3.105 (-7%) | 6.519 -> 6.352 (-3%) |

The instruction counts hold across runs (three control runs per scene: e.g. fight EE-affected 3.900 / 3.892 / 3.935; the sign-tested build, two runs, gave -15% / -25% / -30% / -14% and `-9.5%` game-owned in the fight, the masked-only build with the divider gains another 7-9 points); **the cycles do not follow the instructions**: -7% to +2% in the EE-affected categories, within what one build's runs differ by on this loaded host (control runs of one scene: 2.874 / 2.948 / 3.350 M cycles in the fight), so this table does not show a time saving on the Zen 5 host; the work removed was cheap work (the call, the stack traffic, the x87 clamp: IPC 1.5-2), and the 20% larger `.text` and the table lookups give some back. What it does show is the instruction budget of section 5: fewer instructions for a core that has no out-of-order window. (The plan estimated -0.8 M for the fight and -0.37 M for the lounge; measured -0.68 M and -0.12 M in the wrapper category, the rest of the inline code being counted in the callers' categories. The residual cost of the adds is 8-14 instructions each: the masked add, the check.)

**Row 2: the per-add call is gone from the animation hot spots by row 1; one more exact fast path was worth writing, the divider; the rest is not worth hand-annotating.** `p4pc_ee_div` (x87 hosts) divided through the clamping formulation (about 80 instructions and the stack round trip); now operands and results with a normal exponent divide in extended precision and narrow once (`ee_float.c`), the rest take the old path: **0.129 -> 0.067 M/frame for divides and square roots in the corridor, 0.122 -> ~0.07 in the fight (-48%)**, 332,624,000 results per target against the clamped x87 and the integer divider (`ee_add_inline.sh --test div`: lx, x64, w32, w64: 0 differences; leaving the clamp out is caught, 12 million). What the animation functions cost after row 1 (outermost function, inlined helpers included, M instructions per frame): fight `func_00415bc0` 0.164 + `func_00415ad0` 0.108 + `p4_anim_slerp` 0.035 = 0.31 (5% of the game-owned 5.9; an earlier batch's call graph put 0.47 M of EE helper instructions on `func_00415bc0` and `p4_anim_slerp` of 1.15 M before: with their own 0.11 M about 0.58 M, **-47%**); entrance 0.14; corridor 0.10; lounge 0.04; the EE libm cores (`func_0052c398` sqrtf, `func_0052d2d8`, `func_0052dc48`, `func_0052c000`) 0.005-0.02 in every scene. The remaining adds of those functions cannot be cut by hand-annotating signs or finiteness: a sum of squares needs no sign test (-6 of 13 instructions), a `1.0f - x` needs no sign test either, the half-float decodes bound exponent differences, and a validated whole-function path could drop the exponent-255 tests (-4 of 13..19 per add); from the per-site instruction counts of `func_00415ad0` and `func_00415bc0` (the profile of the final binary by source line) the sites that qualify would save about 0.02-0.03 M/frame in the fight (an estimate, 0.4% of game-owned; not built) at the price of annotated copies of retail's functions in two include trees (the P4 library's `rtanim_half.h` is Izanagi's, the P3 one Orpheus'). Not done, on the numbers.

**The lean profile (proposed definition, `P3_PROFILE=lean`, a cmake option and a set of run-time defaults; the default build is untouched)**: rows 1, 2, 3, 7 and 8 on; sound mixing and ADX decode compiled out of the game thread (9); the DATE rectangle and the exact ZF blend
off (measured: no CPU saving, they are GPU-side exactness: `P4PC_DATE_RECT=0` 0.689 M p4gl against 0.657, `P4PC_GS_BLEND_IM2D_ZF=0` 0.679 M: leave them to the GPU's capabilities); the 32-bit address model of row 10; everything of row 11 unchanged. What stays identical
to the default is the game's state: the matrix and oracle guards are the same, only the pixel guard is relaxed to "the documented differences".

What not to do: **plain float adds** (the first thing the maintainer asked about) change the game's own walks (section 4); the `-DP4_EE_FLOAT=OFF` build does not even link (the mirror renames `sqrtf`).

---

## 7. Not done, not known

* The interleaved A/B of the present-stall fixes was inconclusive (section 0.4): fixes 1a / 1b / 4 are proposals; the maintainer's own-session trace (section 0.4) or an induced-contention run would settle them.
* No Linux x86-64 build exists in the harness (the Windows x64 build was profiled instead); the Linux numbers are i386.
* No ARM measurement; the conversion factors of section 5 are assumptions (a 3DS port would measure its own IPC; 0.3-0.8 would move the budget table 2x either way).
* Cutscenes, summons and the Velvet Room were not profiled; a Persona's effect burst can cost more than the fight at the wheel.
* One run per cell on a shared machine: every millisecond value is a sample. The **trends** (stalls in the driver, not in the game; the instruction census) are repeated across scenes and platforms; the corridor stall with / without GPU skinning is two runs each (1 of 2 against 0 of 2): a lead, not a proof.

---

## 8. (2026-12-08): VU0 without the register-file stores nobody reads (row 8) and the audio refill (row 6)

Branch `native/vu0-audio` (worktree `<work>/batch`), evidence in `<evidence>/`.

### 8.1 VU0 (row 8)

**What the "VU0 emulation" category is.** an earlier batch's per-symbol lists (`runs/cat-oh1-lx-<shared-host>-*-turbo-t1.json`, `symbols["VU0 emulation"]`) are almost entirely the **clean layer's providers** (`rwcVu0MatrixProduct`, `rwcVuLoadRow`,
`rwcVuNativeMode`, `rwcVuMaxExp`, `rwcVuTransform`: the pinned `src/rwclean/rwc_vu0.c`, Izanagi's file); the port's `p4_vu0_*` helpers (the decomp's effect code, already packed SIMD) are 1-2% of the category.
The layer **already has** the native route the row asks for (`rwcVuNativeMatrix`: host vector instructions whenever no operand has an all-ones exponent and the thread is in the EE float mode, tests/rwc_vu0_fast_test.c); what it
still paid was (a) the register-file effects of retail's VU0 routines (`rwcVuLoadRow` x8 and `rwcVuSetXyz` x5 per matrix product: **30-36% of the category's samples**), (b) 12 + 3 scalar exponent tests per row and the
matrix's rows loaded again for every input, (c) two 64-byte copies. How often: the counting build over the 41 routes below, **1,008 matrix products, 44 points, 2.6 vectors and 13 point arrays per flip** on average
(fight route `bt` 985 / 44.7 / 3.2 / 6.2; New Game `ng` 633 / 21.7 / 1.6 / 1.7; the Tartarus grind `gc` 1,055 / 53.8 / 1.8 / 41.4; `sl66` 1,317 / 48.0 / 2.3 / 9.9); the slot version (`rwcVu0MatrixMultiply`) is never called.

**What was changed.** `config/rwclean/port/rwc_vu0.c`, the port's variant of the pinned file (docs/p3/RWCLEAN.md "Port variants of pinned files": same functions and markers, compiled in place of the pin's on every
target, the pin's sha256 tag refusing a stale copy): the registers nobody reads are not stored, and the native route is fused (the operands of a product tested once with four-wide integer ops, matrix rows and results
in registers, the arithmetic and its order the pin's: `right * x + up * y`, `+ at * z`, `+ pos`). The exact emulation (`rwcVuTransformSlow`) takes every input when any operand has an all-ones exponent or the thread is
not in the EE mode, as before. **Kept** (not provable dead): vf10-vf12's x, y, z (the product's result rows, which later VU0 code that does not load them first would see) and the padding words the product reads from
vf10-vf12's w and writes to the destination (state the game sees: the pin's behaviour).

**The audit.**
* *Static* (`tools/p3/vu0_live.py`, run on the build's generated mirror, `gen/decomp` + the library unit `code1_003e.c`: the 8 files with a `p4_vu0_*` call, and the 8 generated overrides; `live-all.txt`, `vu0-live-local-with-overrides.txt`): per function, in
  text order, every read of a provider-written lane (vf1-vf13, accumulator xyz) not covered by a write in the same function since the last call (a call may be a provider) and not inside a block that has closed;
  the effect code's static inline helpers and header macros are expanded. Flagged: **vf2 lane w, vf10, vf11, vf12**. Not flagged, so no reader can take them from a provider whatever route runs: **vf1, vf3-vf9, vf13 and the
  accumulator**. The vf2.w reads are `qmfc2` of the whole register in `EFFECT_VU_DOT3_V0` and its twin in `mdlEffect.c`, whose consumers keep word 0 only (`p3a_mov32` / `p3a_get_bits` of a float): unobservable. vf10-vf12
  are read after calls (`RwFrameGetLTM` through `mdlEffectAimDirection`, `mdlFileBuildAxisRotation`, a function pointer) that can reach a matrix product: **not dropped**.
* *Run time* (`-DCMAKE_C_FLAGS=-DP4PC_VU0_COUNT=1`, `include/p4pc/vu0.h` + `src/vu0.c`; the pin's stores plus a per-lane taint of the provider that wrote it, cleared by any write of the game's VU0 code, a counter per
  provider / register / lane for every read of a tainted lane): the story and facility sets, 41 routes, Linux i386, **1,151,386 flips, 1,160,409,071 matrix products, 51,065,119 points, 3,028,048 vectors, 14,865,555 point arrays,
  42,658 vector arrays: 172 tainted reads in all, every one vf2 lane w of a product** (`vu0-count-table.txt`; 0 for vf1, vf3-vf13 and the accumulator, **vf10-vf12 included**).
* *Check build* (`-DP4PC_VU0_CHECK`): the pin's code runs beside the variant's on every call and the memory results and every kept register lane are compared: 8.3.

**Cost** (`tools/p3/test/rwc_vu0_bench.c`, `perf stat -e instructions:u`, Linux i386 static, <shared-host>, (N - 0 calls) / N, 2,000,000 calls over 64 random normal matrices; the loop's own ~10 instructions are in both):

| call | the pin's `rwc_vu0.c` | the variant | saved |
|---|---|---|---|
| matrix product | 432 | **219** | -49% |
| transform of a point | 242 | **116** | -52% |
| transform of a vector | 227 | **111** | -51% |
| 16 points | 1,381 | **752** | -46% |

At the route-average call rates above that is about **-0.21 M instructions per flip** from the products, -0.006 M from the points and -0.004 M from the arrays: **-0.22 M** (the fight route `bt`: -0.21 M of 5.08 M game-owned, -4%; New Game: -0.14 M).
**Measured on the game** (an earlier batch's method: `tools/p3/perf/perfrec.sh` + `perfcat.py`, `P4PC_TURBO=1` with draws, 3000-flip bench window, <shared-host>, instructions of the game thread by category; the control is `origin/main` `3526c9b`, the other this
branch; `perf-vu0-category.txt`, `cat-n3perf-*.json`): the **"VU0 emulation" category, fight (bench b): 0.425 -> 0.206 M instructions per frame (-0.22 M, -52%)**; lounge (bench a): 0.033 -> 0.015 M (-0.018 M, -55%). The totals
beside it move by more than that between two runs (the game-owned rows of the fight: 5.31 -> 5.21 M, with the EE-float and skinning rows 0.04-0.07 M higher in the second run: the same spread an earlier batch states for its own recordings), so the
category is the honest figure; against an earlier batch's fight total of 5.08 M the saving is **4%**. The Linux x86-64 and the 64-bit Windows model were not perf-measured (the variant builds and plays identically on both: 8.3).

### 8.3 Proof that nothing else changed

Every run below is remote (`tools/p3/matrix.py`, `rrun.sh`), the control is `origin/main` `3526c9b`, evidence in `<evidence>/matrix-*`:
* **The default build** (commit `45fad3a`, now `3b12e2b` on a work branch; it also carried the audio lookahead, which is inert in a virtual-clock run and was dropped afterwards; the files of the VU0 change (`config/rwclean/port/rwc_vu0.c`, `include/p4pc/vu0.h`, `src/vu0.c`, the cmake and generator files) are byte-identical in the pushed commits, checked with `git diff`; the pre-push guard below ran on the pushed tree itself): story + facility sets, **41 routes x Linux i386, win32 and win64 = 123 runs, `MATRIX PASS`: every route
  ends as the manifest says, 0 `TRAP` lines, `compare.py` largest flip difference 0 and the state lines and the audio sha256 equal across the three targets, and identical to the control's run of each** (3,598 s with the builds; `matrix-lean2/`).
* **The check build** (`-DP4PC_VU0_CHECK`: the pin's code runs beside the variant's on every provider call, the memory results and every kept register lane compared), 41 routes x lx: `MATRIX PASS`, identical to the control, **1,229,105,237 provider calls, 0 mismatching** (`matrix-check/`).
* **Pictures** (`pic1`, <picture-host>'s Radeon, `P4PC_TURBO=1`): the 7 shots pixel for pixel identical to the control's (`matrix-pictures/`).
* The variant against the pin's own file: `tools/p3/test/rwc_vu0_variant_test.c`, 3-4 million random cases per run, **0 mismatches** on x86-64 (Windows clang) and on Linux i386 (the p4pc-ci image, static); the audit counts of 8.1 come from `matrix-count/` (the counting build, its own 41 runs).
* Because every result of the providers (memory words and the kept registers) is identical call by call, nothing the oracle (`docs/p3/ORACLE.md`) compares with the retail game can have moved: the oracle was not run for this change; the retail-vs-port question is unchanged by an identity change.
* Not done: a Linux x86-64 build (the harness has none), a 64-bit Windows perf recording, a separate audit of the 64-bit model's register file (the same source, rewritten by the 64-bit passes; the win64 runs above are identical).

### 8.2 The audio refill (row 6)

**Not done as written, with the measurements why.** The row asks for the ADX streams to be fed from their own thread so that a stalled game thread no longer starves them. Three things found:
1. *What the game sees of a stream is model, not drain.* AXRNA (`src/platform/sound/axrna.c`) reports `GetNumData` / `GetNumRoom` from retail's measured IOP model (a window of 0x2000 frames outstanding, blocks of 512 SPU2 samples on the
   server-pass clock), not from the mixer's real consumption; the ring (0x4000 frames) holds what was transferred and not yet played. Everything the decoder does (ADXSJD passes, ADXSTM reads through CVFS, the SJ counters, ADXT_GetStat)
   is game-visible state advanced by the game's server passes: moving the passes to another thread changes when game code sees them (a run in real time is already not the matrix's run, but the matrix could then not prove anything about it).
2. *A deeper queue of what the decoder has finished is useless.* I built it (the audio thread plays the decoded samples still on the output joints when the ring runs dry; read-only peek of the SJRBF, written beyond the committed ring frames,
   never played in a virtual-clock run; a CHECK mode verifying peek == later transfer) and measured it with the stall injector (`P4PC_STALL_TEST=<period_ms>,<stall_ms>[,<from_flip>]`, `tools/p3/test/audio_stall.route`, <shared-host> llvmpipe,
   `SDL_AUDIODRIVER=dummy`, the title's BGM, 4 runs at once on one host): stalls of 400 / 500 / 800 / 1,500 ms: **no `audio stream gap` at all with or without it** (the BGM's ring holds 1.4-1.6 s at its rate); 2,200 ms stalls: the gap per stall is
   **570 ms with the lookahead off and 544-597 ms with it on**, and the lookahead played **0 frames** during the stalls, i.e. it was empty when the ring ran dry (44 s of it played in the slow first minute, where the game ran at 10 flips/s). The reason is structural: the transfer already
   moves everything the decoder finished up to the IOP window, so the joints are (nearly) empty after each pass; and anything the lookahead plays during a stall the game would have handed over right after it, so it moves audio earlier and the silence later.
   The code was not kept: it is commit `cb47729` (and `9aeed65`, which made it opt-in) of a work branch of the repository; the injector and the route stay.
3. *What would help* is data the game has not asked for yet: a **shadow decoder** that keeps decoding the stream from the input ring (the compressed bytes ADXSTM already read into the handle's input ring, `ibufsize` bytes: its size was not measured) from
   a copy of the decoder's state, ahead of the game's own passes, into a lookahead the audio thread plays when the ring is dry; the game later decodes the same frames and the played ones count as consumed. It needs, per ADXT handle (found from the
   renderer through the ADXT pool's `rna` word, `src/cri/nadx_adxt.c`): the ADXPD's `dly` / `k` / `key` / `smul` / `sadd` (`nadx_obj.h`), the ADXB's `nch` / `blknsmpl` / `fmttype` / `dp.lp_nsmpl`, the ADXSJD's `decpos` / `total_nsmpl` /
   `dtrpsmpl` / `dtrpcnt` / `pad_nsmpl` / `skip_nsmpl` / `dfltfunc`, the input SJRBF's data bytes; it must stop at the loop trap, the stream end, a footer or end-flag frame, and be incremental (decoding 8,192 frames per pass per voice from scratch
   is 0.17 M instructions per flip); the decoders it calls are the pure `func_0053a410` / `func_0053a9b8` of `nadx_decode.c`. A virtual-clock run cannot show it plays, but a CHECK mode (the transfer compares its bytes with the shadow's) can prove it is
   the same bytes in the same order, route by route. Not built: it is an afternoon's work with a verification loop, and the stalls that matter (the GL driver blocking the game thread for 0.5-6 s) are the render path's (rows 3, 4, 5, 1a/1b).
   Until then the audio is protected against a stall of the length of its ring's cushion: **the IOP window's 8,192 frames, 186 ms at 44.1 kHz, longer for streams of a lower rate** (the BGM above survives 1.5 s).

**What is kept**: `P4PC_STALL_TEST` in `src/platform/kernel_thread.c` (dev-only, default off, real-time runs only: the game thread sleeps between two frames) and `tools/p3/test/audio_stall.route`, for the next attempt and for measuring
any change to the render path against the audio.

## 9. (2026-12-08): GPU skinning on by default and the streaming ring (rows 3 and 5)

Method, tables and the evidence are in `docs/platform/performance.md` "an earlier batch"; the data and tools in `<evidence>/` (`retail-skin/`, `lx/`, `wt/`, `scripts/`).

**Row 3 (GPU skinning): decided by retail frames, ON by default** (`P4PC_GPU_SKIN=0` restores the CPU blend). Against PCSX2's software GS at its native 640x448 (`p4hook --timeline`), on 9 aligned battle wheels (538 frame pairs) and the lounge, the pixels where the two paths differ
(3,704 in the wheels) are nearer to retail in the GPU blend's frame for 1,041 and in the CPU blend's for 894 (share 0.538, block-bootstrap interval 0.510-0.568), the mean error on them is 10.22 against 10.02 levels (the difference 0.20, interval -0.04..+0.43), and the whole-frame mean
difference from retail is 5.8606 against 5.8607 levels: neither is measurably farther. Cost: game-thread CPU per frame on the Radeon / Mesa corridor 3.07 -> 2.56 ms (-17%) with the GPU blend alone, 2.46 ms (-20%) with the ring too; on win32 / NVIDIA 0.97 / 1.04 alone (no gain), 0.84 / 0.92 with both.
State and audio are unchanged (the vertices only move pixels by 1-2 levels in a few pixels: a documented difference; the pixel references of later A/Bs are the default's captures).

**Row 5 (streaming ring): done** for `skin_upload`, the near-plane clip copy, the GPU-skin bone palettes and ordinary Im2D draws (`src/render/p4gl_ring.c`: a 16 MB `EXT_buffer_storage` buffer mapped persistently and coherently, one `memcpy` per upload, a fence per frame; `P4PC_STREAM_RING=0` off; falls back per call and
per context). Not converted: Im2D's rect-cell and line paths, Im3D / PTank, one-time static builds. **Pixel-identical** (ring off against on in one binary: 0 differing pixels in 126 captures on win32 / NVIDIA (the first battle wheel of the 4/22 fight 3, 60 frames, and the lounge, 3 frames, each with both skin modes), 120 under Wine / llvmpipe (the wheel, both skin modes), 2 on Mesa / radeonsi (the lounge) and 6
across a replaced GL context with the render thread on and off; ng 49 of 49 on Mesa, a1b 81 of 81 on win32, tart not run; the smoke matrix on Linux / win32 / win64 identical to the control: `PREPUSH PASS`). **Tails, honestly:** under a second game's contention on the Radeon every `glBufferData` of 1 ms or more disappears (0 in 8 ring runs against 120 / 355 calls, 210 / 824 ms, the largest 4.3 / 34.0 ms, in repetition 1 of the CPU- and GPU-skin runs without it, and
8 frames over 50 ms against none in that GPU-skin pair); on a quiet iGPU the 12 corridor runs had no frame over 100 ms in any configuration, so the 0.4-1.7 s stall of cause 2 was **not reproduced** here, neither with nor without the ring. Game-thread CPU per frame falls 12% (CPU skin) on the Radeon and 7-15% on win32.
**Instructions per frame** (perf on <shared-host>, the bench scenes of section 2, game-owned, old default -> new default): lounge 2.086 -> 1.862 M (-11%), corridor 3.360 -> 2.720 (-19%), fight 5.446 -> 3.775 (-31%; the plan estimated -1.52 M for the skinning alone: measured -1.64 M of skinning, 2.203 -> 0.566).
