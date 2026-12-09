# Orpheus: build and run on the local machine, hidden and silent (lbuild.sh / lrun.sh)

These scripts run **hidden game instances on a Windows machine** (Git Bash) for every contributor. Two commands, one each, for any user (Git Bash), the local counterparts of
`rbuild.sh` / `rrun.sh` ([REMOTE](REMOTE.md)): the same interface, the same fetched files, with `local-` in the names instead of `remote-`.

```sh
<local>/lbuild.sh [--head] [--rev REV] [--clean] [--x64] [-j 1]       # build p3pc.exe for YOUR worktree (32-bit by default) -> <local>/out/<key>/
<local>/lrun.sh [-t SECS] [-n TAG] [--x64] [--save-in TAR] [--save-out] [-e VAR=VAL]   # run it hidden and silent; screenshots, log, output -> <shots>/local-<TAG>*
```

(The same scripts are committed in `tools/p3/local/`; `<local>/` holds the shared copy every user calls. Run them **from your own worktree**: the worktree is found from the current
directory, or `--repo DIR` / `ORPHEUS_REPO`, else the main checkout.)


## Configuration

`ORPHEUS_WORK` (default `~/orpheus-work`) is the local work area: `<local>` is `$ORPHEUS_WORK/local` (builds, locks, the compiler cache's links), `<shots>` is `$ORPHEUS_WORK/orpheus-shots`,
`<saves>` is `$ORPHEUS_WORK/orpheus-saves`, `<ccache>` is `$ORPHEUS_WORK/ccache`, and the toolchains (`llvm-mingw`, the SDL3 and FFmpeg prefixes, the two RenderWare inputs) are under
`$ORPHEUS_WORK/toolchains`, `p4pin` and `izref`. Each has its own override (`ORPHEUS_LOCAL`, `ORPHEUS_SHOTS`, `ORPHEUS_SAVES`, `P3W_CCACHE_DIR`, `P3W_TOOLS`, `P3_P4RW_DECOMP`,
`P3_P4RW_IZANAGI`, `P4_PYTHON`). The remote counterparts use the same variables ([REMOTE](REMOTE.md#configuration)).

## The rules, and how they are enforced

| Rule | How |
| --- | --- |
| **No window, no sound, no override** | `lrun.sh` sets `P4PC_HIDDEN_WINDOW=1` and SDL's dummy audio driver (`SDL_AUDIODRIVER=dummy`, `SDL_AUDIO_DRIVER=dummy`) as the *last* thing before it starts the game, after the caller's variables; `-e` of those names is ignored with a message; there is no `--wayland`/visible flag. The window is created hidden (`SDL_WINDOW_HIDDEN`) and never shown, the GL context, the captures and the scripted pad (`P4PC_AUTOPRESS`) still work. Audio is checked through `P4PC_AUDIO_DUMP`. `tools/p3/win/check_hidden.py --launch ...` proves it for a run started through `lrun.sh` (below). |
| **Below-normal priority** | both scripts first set their own process to `BelowNormal` (PowerShell) and every child inherits the class: ninja, clang, python, the game. The log line says "priority below normal". |
| **Builds: `-j2`, one at a time** | `lbuild.sh` takes the lock directory `<local>/locks/build` (waits, printing who holds it, every 30 s) and calls the tree's `tools/p3/win/build.sh`, which runs `ninja -j2` (`-j 1` is allowed, more is capped). |
| **One compiler cache for all worktrees** | `lbuild.sh` compiles through ccache with one cache directory, `<ccache>` (6 GB at most), and the objects in a build directory are hard links to the cache's files: no second copy on disk. A compile that anyone's earlier build did with the same sources, flags and compiler is not run again, whichever worktree it is ([the compiler cache](#the-compiler-cache)). `LBUILD_NOCACHE=1` turns it off. |
| **At most 2 game instances, across all users** | `lrun.sh` takes one of two slot directories `<local>/locks/run.1`, `run.2` (waits, printing the holders). The slot is held until the game has exited (or its `timeout` has: a killed shell does not free it early). `-t` is at most 3600. |
| **Waits, never fails** | a taken lock or slot is waited for; a lock whose owner processes are all gone (tasklist) is taken over. `<local>/locks/` shows who holds what (`owner` file: key, tag, since). |
| **A game is never killed first (Windows kernel-pool leak)** | `lrun.sh` stops a game at its `-t` limit, on Ctrl-C and in its cleanup with a **close request** (`WM_CLOSE` to the game's hidden window, `tools/p3/win/softstop.py`; the port exits through `exit(0)`, which finishes the GPU work and destroys the context), waits up to 10 s, and only then forces it; it sets `P4PC_GLFINISH=1` (a `glFinish` per frame, so no GPU backlog) unless the caller sets it (`-e P4PC_GLFINISH=0` = off; it also lets the render thread run, which `P4PC_GLFINISH` otherwise switches off). See "The Windows GPU kernel leak" below. |
| **Own build directory per worktree** | `<local>/build/<key>-win32` (or `-win64`), `<key>` = `<worktree name>-<6 hex of its path>`. A cold i386 build takes about 10-15 minutes, x64 15-25 (the first build of a source tree nobody built before; another worktree's build of the same sources is [mostly cache hits](#the-compiler-cache): i386 about 6.5 minutes); then it is incremental. |

## lbuild.sh

`lbuild.sh [--head] [--rev REV] [--clean] [--x64] [-j N] [--repo DIR] [--gc] [-- NINJA-TARGETS...]`  (environment: `LBUILD_NOCACHE=1` builds without the [compiler cache](#the-compiler-cache))

* Builds the **working tree** of your worktree in place (no copying: the build directory is elsewhere), or with `--head`/`--rev` the **committed tree**: it is staged in
  `<local>/src/<key>` by `lsync.py` (the files of `git archive REV` plus the decomp submodule at its pinned commit; only changed files are rewritten, so the build stays
  incremental) and other uncommitted edits stay out.
* The toolchain is the one of [WINDOWS](WINDOWS.md) (llvm-mingw 20261006, SDL3/FFmpeg in `<toolchains>/p4win32|p4win64`, the P4 decomp pin `<p4pin>`, Izanagi `<izanagi>`);
  the `P4PC_LLVM_MINGW`, `P4_WIN32_PREFIX`, `P4_WIN64_PREFIX`, `P3_P4RW_DECOMP`, `P3_P4RW_IZANAGI` variables override it.
* `--x64`: the 64-bit guest-memory build ([WINDOWS](WINDOWS.md#x64)); `--clean` deletes your build directory first; `--gc` deletes build directories whose worktree is gone.
* Compiles go through the shared [compiler cache](#the-compiler-cache) (ccache, hard links, one directory for every worktree); the log ends with what it did (`compiler cache in this build: N hits ..., M misses`).
* Result: `<local>/out/<key>/win32|win64/p3pc-<sha12>.exe` (a name of the content: a game that is running keeps its file; the 5 newest are kept) with the DLLs it needs,
  `p3pc.info` (what it was built from: commit, "+ local changes", time) and `p3pc.latest` (the name `lrun.sh` runs); log `<local>/out/<key>/lbuild.log`. Exit code = the build's.

## The compiler cache

One cache for every worktree: **ccache 4.14.4** (the official Windows build, `<toolchains>/ccache/ccache.exe`) with the cache directory `<ccache>`, at most 6 GB (`max_size`; the least recently used entries go first; the objects of a full i386 build are 23 MB, of an x64 build 47 MB).
`lbuild.sh` sets the policy in the environment of every build, so that no other `ccache.conf` changes it:

| Setting | Value | Why |
| --- | --- | --- |
| `hard_link` | true | an object in a build directory is a **hard link to the cache's file** (`fsutil hardlink list <obj>` names both; `du` counts the bytes once): no second copy. Checked on an x64 build of a second worktree: 789 of its 1,029 objects have a second link (the 789 compiles of the cache; the others are not compiler runs). ccache makes such files read-only; nothing in the build writes an object in place (`p4rw_bind` makes new files with `objcopy src dst`). |
| `compression` | false | `hard_link` needs it. |
| `max_size` | 6G | |
| `base_dir` | not set | **Not needed, and wrong here**: `base_dir` makes paths relative to the current directory, and `../../../<worktree name>/include` still contains the worktree's name, so two worktrees never share a key (an earlier batch measured it: two copies of one tree in `wtA` and `wtB` miss each other with `base_dir` set); on the Linux hosts it also changes the object bytes (docs/p3/REMOTE.md "Compiler cache"). The paths are made equal instead, see below. |
| `sloppiness` | none | no `time_macros`: the RenderWare headers of the P4 pin spell `__DATE__`/`__TIME__` (`#pragma comment`), so `lbuild.sh` exports `SOURCE_DATE_EPOCH=0` (as the CI profile does), the compiler expands them to one fixed value and ccache hashes that value instead of the day. |
| compiler check | `mtime` (default) | the compiler is the one llvm-mingw `clang.exe`. |

**Why two worktrees can share an entry.** ccache hashes the command line and the preprocessed text, and both contain the worktree's path (`-I<work>/<worktree>/include`, `# 1 "<work>/<worktree>/src/x.c"`), and
`-g1` puts the paths into the object. So `lbuild.sh` makes the compile see the same paths for every worktree: while it holds the build lock it points two directory junctions,
`<local>/cc/src` and `<local>/cc/build`, at the tree and the build directory it builds, and puts `real path=canonical path` pairs in `P3W_CC_MAP`. Every compile of the build goes through
`tools/p3/local/lcc.py` (the CMake compiler launcher, `python lcc.py ccache clang ...`) or `tools/ee_float_cc.py` (the launcher of the decomp mirror and the x64 units, which has the same mapping): they replace
the real paths in the arguments (and the options of the launcher, and for the 64-bit units the line markers of the preprocessed text) by the canonical ones, run the compile in `cc/build`, and rewrite the
dependency file (`-MF`) back to the real paths, so that ninja's graph names the real files. **Only the compile sees the junctions**: Python's `Path.resolve()` follows a junction to its target (the first
version made the junctions the CMake source directory and `gen_port.py mirror` failed with `'...gen/decomp.stage/...' is not in the subpath of '.../cc/build/gen/decomp.stage'`), so CMake, ninja and the
generator scripts keep the real paths. The log shows your real paths again (`lbuild.sh` filters the canonical ones out of its output). Consequences: the same sources give the same objects and the same executable
(including its debug-info paths, which name `<local>/cc/...`) whichever worktree builds them; compile diagnostics replayed from the cache are the original's.

**What is cached.** Every compile step of `p3pc`: the plain ones (`p3port`, `p3pc`, the assembler file; CMake launcher) and the decomp mirror, the Persona 4 RenderWare library, the clean layer and the native
float files (`ee_float_cc.py`, which with `P3W_CCACHE` set runs `ccache <clang> <args>` with `CCACHE_PREFIX` naming itself: ccache hashes the real compiler, the arguments and the preprocessed unit
and only on a miss runs the printf rewrite, the IR rewrite and the optimised back end; the hash also covers `ee_float_cc.py`, `build_cache.py`, `gen_port.py`, `port64/gptr_rewrite.py`, `port64/printf_rewrite.py`
and the launcher options). **Not cached**: what is not a compiler run: the mirror generation (`gen_port.py mirror`, about 100 s), the 64-bit rewrites, ABI tables and seam files (Python), `p4rw_bind`, the link.
That is why the cache shortens an **i386** build a lot and an **x64** build hardly (below); on the Linux hosts `rbuild.sh` also has Izanagi's generated-output cache for those Python steps (keyed by absolute paths, which only the container's fixed paths make shareable: not used here).
`ccache` is **not on `PATH`**, on purpose: a `tools/ee_float_cc.py` without this change finds a `ccache` there and caches its front end alone, rewriting the hard-linked `.ll` in place. A tree older than this change compiles its decomp units with their real paths (a miss, never a wrong object).

**Measured** (2026-12-08, commit `d214165`, `lbuild.sh --head --clean` each; the PC was shared with other users' work, so times vary by 10-20%; the cache is a different 6 GB-capped directory per test, empty at the start):

| Build | no cache | cache, empty (first worktree) | cache, second worktree (another path, same commit) |
| --- | --- | --- | --- |
| win32 | 650 s | 728 s (685 misses) | **404 s, 685 of 685 hits**; the same commit without the cache in that worktree: 606 s |
| x64 | 1,203 s | 960 s (93 hits of 789: units compiled twice in one build) | 1,059 s, **789 of 789 hits** (the Python steps are not cached: no time gained) |

**Byte identity** (sha256 of `p3pc.exe`, clean build directories, same commit): win32 `20fd05b57c383f7e09f1b1f571b8d3a2fa7be2576c220c5428fc739b1f0ebc6f` in all four builds (no cache, cache empty, cache full in a second worktree, no cache in the second worktree);
x64 `79067726d8090746fff1ee8303d25d3e84f61ec3a3d867520cd2248eacd589a1` in all three builds.

**In use.** Nothing to do: `lbuild.sh` does it and ends with `lbuild.sh: compiler cache in this build: N hits (D direct, P preprocessed), M misses, U not cacheable` and the cache size. `LBUILD_NOCACHE=1 lbuild.sh`
builds without ccache (the canonical paths stay, so the executable is the same bytes; a build directory made the other way is reconfigured once and compiled once more). By hand:
`CCACHE_DIR=<ccache> <toolchains>/ccache/ccache.exe -s` (`-z` zeroes the shared counters: do not), `-C` empties the cache. Never edit an object file in place (that edits the cache entry);
`ccache` checks the size of a hard-linked object and reports a mismatch as a miss. A build that was not started by `lbuild.sh` has no `P3W_CC_MAP`: it compiles with its real paths and is not shared.
To run `ninja` by hand in a build directory, do it through `lbuild.sh -- <targets>` (it holds the lock and points the junctions at your tree).

## lrun.sh

`lrun.sh [-t SECS] [-n TAG] [--x64] [--save] [--save-in TAR] [--save-out] [--gdb FILE] [--bin EXE] [--repo DIR] [-e VAR=VAL]...`

* Runs the `p3pc.exe` that `lbuild.sh` built for your worktree. Every exported `P4PC_*` variable of the caller reaches the game (`P4PC_AUTOPRESS`, `P4PC_CAPTURE_FRAMES`, `P4PC_TURBO`,
  `P4PC_MC_NO_CARD`, `P4PC_AUDIO_DUMP`, ...), plus `-e VAR=VAL`. Set by the script (the caller's values of the first five are ignored): `P4PC_ISO` (the disc on the local machine), `P4PC_LOG_FILE`,
  `P4PC_SAVE_DIR`, `P4PC_CAPTURE_PNG`, `P4PC_DIAG=1`; defaults `P4PC_TRAP_CONTINUE=1` and `P4PC_CONFIG=none` (**no settings file**: the defaults, so a run does not read or write the maintainer's
  `%APPDATA%\p3pc` settings; the shader cache there is shared and harmless).
* Each run has its own directory `<local>/run/<key>/<TAG>` (12 newest kept) and its own empty memory-card folder (`--save`: one shared per worktree, `<local>/save/<key>`;
  `--save-in TAR`: start from a fixture tar such as `<saves>/dorm-4-18-evening.save.tar`, never written; `--save-out`: keep the card as `<saves>/<TAG>.save.tar`).
* `-t SECS`: wall-clock limit, default 90 (exit code 137 = stopped at the limit, the normal end of a timed run, **whatever the game's own exit code was**; the script stops the game at the limit with a close request first and waits 10 s before it ends the process tree, and a detached backup does the same if the shell is killed; the line `time limit reached; soft stop: left by itself after N s` or `... failed ...: forced` says which). `--gdb FILE` (x64 only): `gdb -batch` with the commands of FILE (gdb has no window: it is forced at once).
* **Audio dumps**: `P4PC_AUDIO_DUMP=dump.wav` (or `/orpheus/run/<TAG>/dump.wav`, the rrun.sh spelling) writes into the run directory and the file is **moved** to
  `<shots>/local-<TAG>.dump.wav` (a WAV can be hundreds of MB). `P4PC_AUDIO_FLIPS=a-b` limits it, `tools/p3/audio_cmp.py A.wav B.wav` compares two.
* Fetched into `<shots>/`: `local-<TAG>_<frame>.png`, `local-<TAG>.out` (stdout+stderr: GL renderer, p4diag lines, traps), `local-<TAG>.env` (the game's `P4PC_*`/`SDL_AUDIO*`
  environment), `local-<TAG>.log`, `local-<TAG>.crash.log` (only after a crash), `local-<TAG>.<name>` for any other file the run wrote. The script prints the renderer line and
  the last three `p4diag: perf` lines. **Pick a tag nobody else uses** (the shots directory is shared; an earlier run of the same tag is replaced).

Example (the 4/18 load-and-walk of the M4 report, 32-bit build):

```sh
cd <work>/orpheus-yourtree
<local>/lbuild.sh                                   # first time: cold build; later: incremental
P4PC_AUTOPRESS_FRAMES=1 P4PC_TURBO=1 P4PC_AUTOPRESS="$(cat <work>/x64tmp/ap_load_walk.txt)" P4PC_CAPTURE_FRAMES=1700,3500,3900 \
  <local>/lrun.sh -t 90 -n me-lw --save-in <saves>/dorm-4-18-evening.save.tar
```

## Proof that nothing is shown

`python tools/p3/win/check_hidden.py --secs 40 --launch bash <local>/lrun.sh -t 30 -n hid1` starts the command and polls every top-level window of its whole process tree
(`EnumWindows`) and the foreground window for the length of the check: it fails when a window of the tree is ever visible, is ever the foreground window, or when the foreground window
changes (a focus steal), and when it never saw a window of the game at all (nothing proven). Measured (15:30 EST, 4/18 load-and-walk with `--save-in`): `836 polls in 44s (769 with a window
of the tree), top-level windows of the tree: 7 ((untitled), (untitled), Default IME, Default IME, Persona 4 PC, SDL_app, __wglDummyWindowFodder); visible polls: 0; foreground changes: 0;
foreground was ours: 0 -> OK: nothing shown, no focus change`.

## Measured (the pipeline's own checks, 15:16-15:40 EST)

* Cold i386 build of the x64 worktree through `lbuild.sh`: `build 582.8s` (about 10 minutes at `-j2`, below normal); `ninja` and `python` of the build show `BelowNormal` in `Get-Process`.
* Three `lrun.sh` started within three seconds (`-t 12`): `tasklist` showed at most 2 game processes at once; the third printed `waiting for a game slot (2 at a time): [... lt-s1 ...] [... lt-s2 ...]`,
  got a slot after 10.9 s and ran its 12 s. A second `lbuild.sh` (another worktree) printed `waiting for the build lock: held by ...` and went on when the lock was released.
* The game process of an `lrun.sh` run is `BelowNormal`; `local-<TAG>.env` shows `P4PC_HIDDEN_WINDOW=1`, `SDL_AUDIODRIVER=dummy`, `SDL_AUDIO_DRIVER=dummy` even after `-e P4PC_HIDDEN_WINDOW=0 -e SDL_AUDIODRIVER=wasapi`
  (both ignored with a message); `lrun.sh --wayland` is refused.
* Against the older Windows script (`tools/p3/win/run.sh`, same tree, same fixture and route): shots at flips 1700/3500/3700/3900 and the audio dump (`P4PC_AUDIO_DUMP`, flips 0-3950, 6,577,771 frames) are
  identical (**0 differing samples**; **0 differing pixels** with `-e P4PC_CONFIG=<the maintainer's p4pc.ini>`). With the default `P4PC_CONFIG=none` **94 pixels differ by at most 2 levels** (the maintainer's
  ini spells values such as `present = blit`, `feedback = native` that the defaults resolve slightly differently): compare `lrun.sh` runs with `lrun.sh` runs, or pass the ini to compare with older Windows references.
* `lbuild.sh --head` stages the committed tree (6,134 files + the decomp at its pin; a second sync: 0 written) and configures it; `--x64` configures the `-win64` directory.

## Disk (the maintainer's C: drive is nearly full)

* **Delete audio dumps after each comparison** (`local-<TAG>.dump.wav` lands in `<shots>/`; an `ap_a1` route dump is over 1 GB). Keep at most one baseline WAV per route you still compare against and write its
  frame count and sha256 down (`tools/p3/audio_cmp.py` prints the frames; `sha256sum`) so it can be regenerated; never more than about 2 GB of dumps per user.
* Delete the screenshots and run directories of finished experiments (`<local>/run/<key>/` keeps the 12 newest runs; `lbuild.sh` keeps the 2 newest exes per build kind); keep only what a doc or report cites, and compress long logs
  (`gzip`, or keep just the lines that matter).
* `lbuild.sh --gc` removes the build directories (about 160-190 MB each) of worktrees that are gone (it knows a directory's worktree from `lbuild.tree`, else from `repo=` in the `p3pc.info` of its last result), and the staged `--head` tree (about 140 MB) of a key that has none left; a worktree you no longer use: delete `<local>/build/<key>-win32|win64` and `<local>/out/<key>`.
* The compiler cache, `<ccache>`, is shared by everyone and capped at 6 GB (it held 47 MB after a full x64 build: the objects are small; the build directories hold the generated sources). An object in a build directory is a hard link to the cache's file, so deleting the build directory frees nothing that the cache still holds and `du` counts it once.

## The Windows GPU kernel leak: why a game is stopped softly, what the port does, how to measure (2026-12-08)

**The bug** (Izanagi's analysis: `PoolLeak-FINAL.md`, class in `docs/p3/bug-classes.md`). `dxgkrnl.sys` keeps one non-paged pool entry (tag `DxPd`, 4512 bytes = 2 pages, **~8 KB**) for every GPU
submission that has not retired. When a process dies (`TerminateProcess`, `taskkill /F`, `timeout -s KILL`, `os._exit`, a crash) with its GL context alive and submissions pending, those entries are **never freed until the
next reboot**; WGL and Vulkan put no limit on how much a process queues. About 1.8 million entries (14 GB of the PC's 32 GB) had piled up in nine days, the machine runs out of memory, and the maintainer's games stutter.

**What Orpheus does about it** (all on by default; the code is `src/render/p4gl_fence.c`, `p4gl_context.c`, `p4gl_rt.c`, `src/platform/os/os_win32.c`, `src/platform/pad/pad_sdl.c`):

| situation | before | now |
| --- | --- | --- |
| orderly end: `exit()` anywhere (the window's close request, the input script's `exit N`, a failed check, a timed run's end) | the render thread stopped, the context stayed alive and queued | an `atexit` handler (`contextAtExit`) stops the render thread (it runs what it was given and `glFinish`es), finishes the GPU work and **destroys the context** |
| the window's close request (`WM_CLOSE`: a user's close button, a harness's stop) | ignored by a hidden window (SDL gave no `SDL_EVENT_QUIT`; measured: 10 s of `taskkill` without `/F` did nothing) | `SDL_EVENT_WINDOW_CLOSE_REQUESTED` of the game window quits like `SDL_EVENT_QUIT` (`pad_sdl.c`): `exit(0)`, the orderly end above |
| crash (`crash_handler`) or `abort()` | `TerminateProcess` with whatever was queued | `p4_os_crash_cleanup` (`contextCrashFinish`) first: the faulting thread `glFinish`es if it owns the context, else asks the render thread (`p4gl_rt_stop_nowait`, 3 s), under a 5 s watchdog |
| while running with no vsync-paced swap (hidden window, `P4PC_OFFSCREEN`, `P4PC_TURBO`, `P4PC_VIRTUAL_CLOCK`, `video.vsync` off) | unbounded queue | **a ring of fences, OPT-IN since 12/8** (`P4PC_FRAMES_IN_FLIGHT=1..4`; off by default, see "The fence ring is opt-in" below): `glFenceSync` per frame, wait for the frame `depth` back, so at most that many frames are queued. an earlier batch made depth 2 the default on Windows; it is not default any more |
| `P4PC_GLFINISH=0` | meant "on" (any value) | means off (`p4gl_context.c`, `p4gl_rt.c`) |

`P4PC_TEST_CRASH=segv:N|abort:N` (a test hook next to `P4PC_TEST_CONTEXT_LOSS`) makes the game jump to address 0 or call `abort()` at presented frame N, to test the crash path.

**What the harness does** (every script below was changed; the old copies are `*.pre-batch` beside them):

* `<local>/llib.sh` (`tools/p3/local/llib.sh`): `llib_soft_stop MSYSPID [SECS]` (close request via `tools/p3/win/softstop.py --post`, wait, then `taskkill /F /T`; a process with no window is forced at once),
  `llib_run_limited SECS CMD...` (`timeout -s KILL` with the soft stop first; 137 at the limit), `llib_post_close WINPID IMAGEGLOB` (for a detached backup; only while the pid still is that image). `LLIB_FORCE_STOP=1` skips the close
  request: a **measurement** switch (`poolrun.sh`), never for real runs.
* `lrun.sh`: the limit, the cleanup trap and the detached backup soft-stop first; `P4PC_GLFINISH=1` by default; the exit code stays 137 at the limit.
* `tools/p3/win/run.sh` (`llib_run_limited`, `P4PC_GLFINISH` default), `tools/p3/win/check_hidden.py` and `keys.py` (`softstop.soft_stop`), `run.sh` of the earlier Windows runs, `<work>/batch/run_p4.sh`, `<work>/batch/run4.sh`
  (`go.sh` calls `run4.sh`; Izanagi's `p4pc64w.exe` honours the same variables).
* **Not changed on purpose:** `tools/p3/oracle/runhook.py` (the retail oracle): p4hook has no window and **no GPU context** (the null renderer, or with `--software-gs` the software rasteriser: `software_gs` in Izanagi's
  `tools/pcsx2_trace/hook/patches/0005-windows-native.patch`), so killing it queues and leaks nothing. Remote runs (Linux, Wine on Linux) are not affected by the bug and are left alone, and Izanagi's P4 gate and land
  tools in `tools/` (`local_gates.py`, `land_*.py`, `pc_*.py`) belong to his lane (his PoolFix work).
* **If you write a runner for a Windows GPU process:** never `taskkill /F`, `Popen.kill`, `timeout -s KILL` or `Stop-Process` as the first move: `softstop.soft_stop(popen)` (Python) or `llib_soft_stop` / `llib_run_limited`
  (bash), and `P4PC_GLFINISH=1` (or a binary run with `P4PC_FRAMES_IN_FLIGHT=2`, which is opt-in).

**Measuring** (read-only, no admin): `python tools/p3/win/poolcount.py` prints the live `DxPd` and `Via5` entries (`Via5` = the scheduler's packet of a *live* process's pending submission) and the **leaked floor = DxPd - Via5**
(the entries nothing explains: x 8 KB = the kernel memory); `--floor` takes the lowest of n samples, `--watch SECS` samples for a while. `tools/p3/local/poolrun.sh TAG [lrun.sh args]` brackets one `lrun.sh` run with it
(floor before, floor 15 s after, the Via5 levels during the run; `<shots>/local-TAG.pool` and `.pool.csv`). Izanagi's `pool_guard.py` is the same sum with warn/fail limits
(`pool_guard.py || echo "pool pressure"` before a batch). **The noise**: other GPU programs on the local machine (the maintainer's games, Izanagi's tests) hold hundreds of thousands of entries for seconds at a time, so only the floor
(not `DxPd` itself) is comparable, and it moves by about +-500 entries by itself; a real leak is thousands.

**Measured** (04:27-04:57 EST 12/8, win32, `dorm-4-18-evening` load-and-walk route of the example above, `P4PC_TURBO=1`, hidden, below normal; the PC's GPU was shared with another program's backlog (Via5 median 200-300k in
several runs, which also slowed the games to 15-200 fps); `<evidence>/`). Baseline binary `p3pc-01ae47348257` = `4b965bf` (origin/main), new `p3pc-84e6c3ef64e7`:

| run | stop | leaked floor change |
| --- | --- | --- |
| old binary, scale 1, no GLFINISH, forced (`LLIB_FORCE_STOP=1`) | `taskkill /F` | -1116 (noise) |
| old, `P4PC_RESOLUTION=scale:3` (GPU-bound), forced | `taskkill /F` | **+1149** (Izanagi's floorwatch logged +1030..+1570 entries at that minute with `p3pc-01ae47348257.exe` among the suspects); the repeat: -45 |
| old, scale 6, forced; old, `P4PC_OFFSCREEN=1` scale 3 and 4 (no swap at all), forced | `taskkill /F` | +7, +472, -142 |
| new, fence ring (`P4PC_GLFINISH=0`), scale 3, forced | `taskkill /F` | -245 |
| new, default stop (`lrun.sh`: close request, `P4PC_GLFINISH=1`) | soft, left after 0 s | -40; -717 |
| new, ring, soft stop | soft, left by itself after 1-6 s, `p4diag: clean exit` | -867 (render thread), +647 (under another process's 250k backlog) |
| `P4PC_OFFSCREEN=1`, scale 3 (no swap), 45 s, 05:12-05:16 EST: old forced / new ring soft / new `P4PC_FRAMES_IN_FLIGHT=0` soft | `taskkill /F` / left after 3 s / left after 1 s | -335 / -137 / +71 (Via5 during the runs is the other program's: median 305k / 175k / **2,233 = idle: with no ring the game's own backlog was ~0**) |
| new, crash path: `P4PC_TEST_CRASH=segv:600` (no render thread) and `abort:600` with `P4PC_RENDER_THREAD=1` | exit code 3 after `finishing the queued GPU work`, no hang | -237; +394 |

So Orpheus's own hidden runs leaked little when killed in these runs, **about 1,000 entries (~10 MB) at the worst, the size of the PC's own noise**: when the GPU is the limit the driver blocks the game once its queue is
deep (the game reports 160 fps and hitches of up to 1.9 s), with the swap and, in the `P4PC_OFFSCREEN` runs, without one, so the backlog stayed bounded by the driver here, not by Orpheus. Which programs produced the PC's 1.8
million entries these runs do not establish (floorwatch's rises of 5,539 and 5,096 entries at 03:45 and 03:48 list `p4pc64w.exe` CI processes of the other project among the suspects, a heuristic: the processes that exited just before). The
changes make the limit explicit (a deeper queue is possible with a heavier scene or another driver) and the end orderly. Captures at flips 1700 / 3500 / 3900 of the old binary, the new one with the ring and the new one with `P4PC_GLFINISH=1` are
byte-identical (sha256 prefixes `2d78f958`, `64423ebc`, `1dcd0476`); one ring run under 280k pending packets of another process differs at 3500 and 3900 (the game stood at a different point: the timing of that
run, not a different picture), `tools/p3/prepush.sh` (below) is the behaviour check.

### The fence ring is opt-in (2026-12-08)

`P4PC_FRAMES_IN_FLIGHT=1..4` turns the ring of `p4gl_fence.c` on; **it is off unless asked for**. Reason: Izanagi's PoolFix frame-sync ring (the same idea, never landed) wedged the GPU scheduler when several render-thread processes ran on the GPU at once,
while main and v0.1.6 without a ring were clean at 4 concurrent games; an earlier batch's depth-2 ring (the default on Windows until this change) was never run in that configuration, and the queue it would bound is not Orpheus's in any measured run (next section).
The exit drain (`atexit` glFinish and context destroy, the crash handlers, the soft stop) stays on: it is what keeps a closing process from leaking.

**Concurrent games** (15:40-17:15 EST 12/8, after the 15:32 reboot; `tools/p3/win/conc.py` via `tools/p3/local/conc.sh`, evidence `<evidence>/conc/`). K hidden games started at the same second on the PC's one GPU (a recent NVIDIA GPU Laptop), **render thread forced on**
(`P4PC_RENDER_THREAD=1`, no `P4PC_GLFINISH`), route `grind-6-6-chunk` from the `tartarus-entrance-6-6` fixture, one memory card each. A watchdog samples every 0.25 s: it soft-stops everything (close request, then 15 s, and only then force) when a game's output has not grown
for 10 s (frames stopped), when the live Via5 count rises 100,000 over its level before the start, or when non-paged pool passes 8 GB. Before each start it waits until no other game process (p3pc, p4pc, pcsx2, p4hook) runs; the games of other users' tools that were running anyway are listed
per run in the evidence (`foreign_gpu_processes`: spotifast, eden, at times Izanagi's `*_smoke64w` tests). Binaries: win32 `p3pc-4a4435b390da` and win64 `p3pc-c42b7833a851` (the ring code of this lane; the ring was on by default in them, `P4PC_FRAMES_IN_FLIGHT=2` / `0` in the runs says which).

| K | ring | load | target | frames per game | Via5 base / median / max | stalls of the ring (frames the GPU still held the frame 2 back) | result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | `TURBO=1` | win32 | 11,689 (30 s) | 1,034 / 1,187 / 1,202 | 0 of 11,690 | clean |
| 4 | **0** | `TURBO=1` | win32 | 12.5k | 1,159 / 1,405 / 1,462 | - | clean (control) |
| 2 / 3 / 4 | 2 | `TURBO=1` | win32 | 13.8k / 11.7k / 8.7k | max 1,311 / 1,372 / 1,530 | 0 | clean |
| 4 | 0 and 2 | `TURBO=1`, `P4PC_RESOLUTION=scale:4` | win32 | 5.0k and 7.6k | max 1,429 and 1,442 | 0 of 30,330 | clean |
| 4 | 0 and 2 | `TURBO=1`, `P4PC_RESOLUTION=scale:8 P4PC_OFFSCREEN=1` (no swap, GPU-bound: 11 ms a frame) | win32 | 3.0k and 2.9k | max 1,649 and 1,587 | 0 of 11,603 | clean |
| 4 | 2 | `TURBO=1` | win64 | 12.0k | 1,364 / 1,588 / 1,709 | 0 of 47,921 | clean |
| 4 | 2 and **0** | `TURBO=2` (the fastest submitter: 1,000 fps a game) | win64 | 39.6k-40.1k and 37.5k-38.0k | max 1,672 and 1,730 | 1,143 of 159,548 (0.7 %), longest 15 ms | clean |
| 4 | 2 | real time (no turbo) | win64 | 1.0k (40 s) | 1,364 / 1,577 / 1,578 | 0 | clean |
| 4 | 2 | `TURBO=2`, to the route's end (150,505 flips each: **identical in all four games**) | win64 / win32 | 150.5k, 90 s | max 1,609 / 1,609 | 6,039 of 602,024 (1.0 %), longest 3.8 ms / 6,446 of 601,679, 7.9 ms | clean; the route ended itself (exit 6) |

In all 17 runs of the table: nobody stalled, every game left by itself within 1 s of the close request (`p4diag: clean exit`), nothing was forced, the leaked floor (DxPd - Via5, `poolcount.py --floor`) did not move (0 -> 0 after the reboot), Via5 stayed within 350 of its level before the start (about 60 live per process), non-paged pool max 1.83 GB.
**The ring did not wedge anything and did not need to bound anything**: with the swap or the driver's own throttle in the way it almost never had to wait (0 stalls up to GPU-bound K=4; 0.7-1 % of the frames at 1,000 fps a game, 4-15 ms), and without it the Via5 count was just as flat (1,730 at K=4 `TURBO=2`, no ring). Izanagi's PoolFix ring (not landed, Izanagi's PoolFix test log: `s4-ring2` 560,841, `s4-ring1` 560,808, `n4-ring-only` 560,802 Via5, drains of 1.8-33 s)
had a different implementation and was not run here; this ring's code does one `glFenceSync`, one `glClientWaitSync(0)` poll and, only when the GPU is behind, a wait in 100 ms steps on the thread that owns the context.
**Decision: it stays opt-in** (`P4PC_FRAMES_IN_FLIGHT=2`). Clean at K=4 with the render thread on is the bar that was asked for, and it is met on the local machine with this driver; but the ring has no measured benefit for an Orpheus process (the swap and the driver bound the queue), a same-idea ring did wedge elsewhere, and the case it
does bound (a GPU-bound loop with no swap, `swapflood.py NOSWAP=1`: +58k Via5 in 2 s unbounded, +15 with the ring) does not occur in the game's own paths. To re-test: `tools/p3/local/conc.sh TAG BINDIR 4:2:2:1:40` (K:ring:turbo:render-thread:seconds, `CONC_ENV="P4PC_RESOLUTION=scale:8 ..."`).

### Via5 is system-wide: read a high count only with the process's own numbers (2026-12-08)

`poolcount.py` reads kernel pool tags, so **`Via5` and `DxPd` count the submissions of every GPU process of the PC**, other users' runs and Izanagi's tests included. Two turbo runs of the same binary and route first read as "the fence ring does not
bound the queue" (an earlier batch `pc1-t1`, `pc1-t1b`, `P4PC_TURBO=1`, `P4PC_GLFINISH=0`: Via5 climbing to 498,852 and 560,647 with non-paged pool 3.3 -> 9.6 GB, the game's log saying `38.6k frames fenced, the CPU waited 0.006 ms a frame`). They were not
Orpheus's queue; the evidence, in order of strength:

* **The same plateaus appear in runs that cannot make them.** an earlier batch's *real-time* (no turbo, 60 fps) win64 run `pc1-r2-w64-exit` (and `pc1-r3-w32-exit`) saw Via5 239,732 at 12:41:45 and **560,844 at 12:42:46**; Izanagi's own
  Izanagi's PoolFix test log logged `peak_via5` 239,628 (`s4-ring0`) and **560,841 (`s4-ring2`, non-paged 10,204 MB)** for his K=4 simultaneous `p4pc64w` runs, the logs written at 12:41:58 and 12:43:30; later rows of that file
  (`s4-ring1` 560,808, `n4-ring-only` 560,802, `n4-default-kill` 586,073 with **174,834 DxPd leaked** by his deliberate forced kill: the leaked floor of the local machine went from 139k to 314k at about 13:20, none of the runs of this section was alive then) say the same. A plateau
  near 560.8k with ~10.2 GB of non-paged pool is the machine's memory limit being hit by somebody's unbounded queue, not a cap of one process.
* **The game's own fence ring never lagged.** `p4gl_fence_report` now says at how many frames the GPU still held the frame `depth` back and the longest wait. Under the same foreign load (4, then 9 other `p4pc64w` plus 4 viewers on the GPU):
  `r5` (win32, `P4PC_TURBO=1`, ring on) 16,681 frames fenced, **0 stalls**, Via5 max 1,521; `r6` (the render thread forced on, `P4PC_RENDER_THREAD=1`) 14,851 frames, **0 stalls**, Via5 max 1,817. 0 stalls means the process never had more than two frames
  queued, whatever the system counter says; 500,000 of its own submissions pending is impossible with that.
* **Orpheus alone does not build a backlog in any of the modes tried** (win32 unless noted; `<evidence>/`; Via5 max, same route `grind-6-6-chunk` from `tartarus-entrance-6-6`, hidden, 60 s, `P4PC_GLFINISH=0`): `P4PC_TURBO=1` ring on 6,629 (`r1`, four foreign `p4pc64w`
  at 15-20 % of the GPU each, the game slowed to 197 fps) and 1,402 (`pc1-t4`); ring **off** (`P4PC_FRAMES_IN_FLIGHT=0`) 1,343 (`pc1-t3`); GPU-bound `P4PC_RESOLUTION=scale:4` with the ring off 6,041 (`r2`); `P4PC_TURBO=2` ring off 1,907 (`r3`), ring on 7,100
  (`pc1-t5`); `P4PC_OFFSCREEN=1` (no swap) `scale:4` ring off 1,539 (`r4`); win64 `P4PC_TURBO=1` 2,207 (`pc1-t6`); render thread on, `TURBO=1` 1,817 (`r6`) and `TURBO=2` 7,812 (`r7`: eight foreign `p4pc64w` on the GPU, the ring stalled the game at 185 of 42,175 frames, the longest wait 21 ms: it was holding the queue). Same route and binary gave 1.4k (`t4`) and 560k (`t1b`): the difference is the
  rest of the PC.
* **Why the driver itself keeps a swapping game bounded, and what the ring is for** (`tools/p3/win/swapflood.py`, one hidden WGL window, `tools/p3/local/swapflood.sh`, results `<evidence>/micro-*.txt`): with `SwapBuffers` (interval 0) a loop at 2,700
  fps, or with 100 full 2048x2048 quads a frame (GPU-bound, 230 fps), queues nothing in any mode (`none`, `ring2`, `finish`): the swap blocks the CPU at the driver's render-ahead limit. **Without a swap nothing throttles**: the same loop with
  `NOSWAP=1` (a `glFlush` per frame, the `P4PC_OFFSCREEN` path) and 10 full 4096x4096 quads a frame queued **+58,536 Via5 in 2 s** (one scheduler packet per flushed frame, 30,000 fps) and was aborted by its own limit (the repeat: +55,840); `ring2` +15 and 0 (the CPU
  waits 1.0-1.5 ms a frame, 908 and 583 fps), `ring1` 0, `finish` 0. So the ring bounds exactly the case that is unbounded; the game's own GPU load on the local machine (a recent NVIDIA GPU) is too small to outrun the swap in any of the runs above.

**Reading a Via5 number.** `tools/p3/local/poolrun.sh` now prints, under its result line, the other processes that had the NVIDIA GL/Vulkan driver loaded during the run (`poolcount.py --foreign-watch`: image names and the most at once; the loaded driver
says they could have been drawing, not that they were) and the game's own `p4gl: GPU frames in flight bounded to N ...` result. A high Via5 with `0 stalls` and foreign GPU processes listed is theirs. Before blaming the process: compare with the tests of the other lanes
running in that minute (Izanagi's PoolFix test log has a row per test with its peak) and see whether the number appears in a run that cannot make it.

## Notes

* **Load**: the game renders on the PC's GPU (OpenGL ES through the NVIDIA driver, a hidden window); a turbo run (`P4PC_TURBO=1`) uses one core flat out. Two instances plus one `-j2` build is
  the most the rules allow at a time.
* A hung or runaway game ends at its `-t` limit (close request, then 10 s, then `taskkill /F /T`). If you kill `lrun.sh` itself (Ctrl-C, `kill`), its trap stops the game the same way; after a hard kill the detached backup does it at the limit.
* x64 runs and builds work the same with `--x64` (separate build directory and out directory); the x64 `gdb` helper scripts of the x64 work (`<work>/x64tmp/gdbrun.sh`) are not part of this.
* To see who holds the lock or the slots: `cat <local>/locks/*/owner`. A leftover lock of a dead process is taken over by the next caller; to clear one by hand,
  `rm -rf <local>/locks/build` (never while a build is really running).
