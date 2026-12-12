# Linux x86-64

[Platform index](../platform.md) · [64-bit model](../port64.md) · [Windows x64](../p3/WINDOWS.md#x64) · [Android](android.md) · [Building](../../BUILDING.md)

Orpheus runs on Linux x86-64 as the same game as the Windows x64 and Android builds: the 64-bit guest-memory model (`docs/port64.md`) compiled for `x86_64-linux-gnu`
(System V, LP64) with the system's clang. It is the main Linux build from the release after this document was written: a player needs no 32-bit libraries (the Linux i386 build
needed i386 SDL3, FFmpeg and Mesa packages, and some distributions are dropping i386; the Steam Deck is x86-64). The i386 build stays: it is the reference the proof matrix compares
the others with (`tools/p3/matrix.py`, target `lx`), and the Windows and Android builds are untouched by this target (their executables have the same sha256 as before: [Proof](#proof)).

## What it is

| | Linux i386 (`lx`) | Linux x86-64 (`l64`) | Windows x64 (`w64`) | Android arm64 |
| --- | --- | --- | --- | --- |
| CMake switch | none (the default) | `-DP3_LINUX64=ON` (`P4_LINUX64`, `P4_PORT64`, `P4_OBJ64=obj64l`) | `toolchain-win64.cmake` | NDK toolchain file |
| Guest memory | the PS2 image at its retail addresses | one mmap'ed 64 MiB block at a multiple of 4 GiB | one `VirtualAlloc`ed block | one mmap'ed block |
| The decomp mirror | compiled as it is (`-m32 -malign-double`) | rewritten per unit by `tools/port64/gptr_rewrite.py`, compiled `-O2 -fPIC` | the same, mingw | the same, NDK |
| Layout oracle of the rewrite | - | `i386-linux-gnu -m32 -malign-double` | `i686-w64-mingw32 -mno-ms-bitfields` | the NDK's `i686-none-linux-android24` |
| ABI | cdecl, x87 results | System V AMD64: pointers 8 bytes, `long` 8 bytes, a by-value struct of two floats in `xmm0` | LLP64, a float struct in one integer register | AAPCS64 |
| Executable | non-PIE ELF at 0x08048000 | **PIE** ELF (see below) | PE, ASLR | `libmain.so` |
| Tables step | `gen_port.py tables` | `tables --ptr64 --pic` (ELF objects) | `--ptr64 --coff64` | `--ptr64 --arm64 --pic` |
| Host libraries (SDL3, FFmpeg) | i386 multiarch | x86_64 (the system's, or `-DP4_LINUX64_PREFIX=` a `ci/win32/build_deps.sh` prefix) | `/opt/p4win64` DLLs | `ci/android/build_deps.sh` |

Everything that is not a target switch is the win64 / Android pipeline: the rewriter and its census, the layout assertions against the i386 oracle, the ABI table
(`gen/obj64l/abi.json`), the seam checkers, the P4 RenderWare library and Izanagi's clean layer rewritten by the library's own steps (`cmake/p3/065-p4rw.cmake`, the objects of the
library under `gen/p4rw/obj64l/`), the tables, the EE arithmetic launcher (`P4_EE_FLOAT_OPS=div,sqrt,addhw`: the host adder inline on x86-64, as on win64).

## Why it is a PIE

A non-PIE x86-64 executable is mapped at 0x400000, inside the first 64 MiB. `p4_h2g_slow` (`src/platform/guest.c`) takes a host "pointer" below `P4_GUEST_SIZE` for an offset (the
SPU2 RAM allocator's addresses, address arithmetic on a null `u8 *`: the real addresses of a host process are far above it) and returns it unchanged, so the first address of the
executable's own image that is stored into guest memory (a function pointer passed to a plugin registry: `rwc_registry.c`, the first run of the first Linux x86-64 build) came back as a word
the function table does not know, and the call of it crashed with the table's `0xDEAD...` tag in the register. Windows x64 and Android cannot show it (their images are at 0x140000000 and in
the high half), Izanagi's Linux x86-64 build has the threshold at one page. `cmake/p3/050-flags.cmake` therefore links `-pie` (and compiles `-fPIE` / `-fPIC`, `P4_PORT64_PIC=1`); the
kernel maps a PIE at 0x55.. or 0x7f..., always above. Do not link this target `-no-pie`.

## Building

On a Debian 13 "trixie" (or a newer Debian or Ubuntu) with the x86-64 development packages (BUILDING.md has the whole list):

```sh
cmake -S . -B build64 -G Ninja -DCMAKE_C_COMPILER=clang -DP3_LINUX64=ON -DP3_P4RW_DECOMP=<Persona 4 decomp at its pin> -DP3_P4RW_IZANAGI=<Izanagi at its pin>
ninja -C build64 p3pc            # p3pc: a dynamic glibc PIE; a cold build is 25-40 minutes at -j2 (the rewrite and compile of 409 units, 89 library units twice, the guards)
```

The maintainers' build: `tools/p3/remote/rbuild.sh --build l64 --cmake "-DP3_LINUX64=ON"` (the `p4pc-ci` image has the x86_64 libraries beside the i386 ones; the generated-output cache of
`rbuild-remote.sh` serves this target like win64). `tools/p3/matrix.sh` builds it as target `l64`. Needs clang 19 or newer (the census baseline is the clang 19 one: `config/port64l_census.txt`),
`llvm-nm`, `llvm-objdump` and `llvm-objcopy` (found by name: `llvm-nm`, `llvm-nm-19`, ...), `-DP4_LINUX64_PREFIX=<dir>` for SDL3 and the LGPL FFmpeg of `ci/win32/build_deps.sh <dir> /usr x86_64-linux-gnu`
(what a release package ships).

## The guards

The x64 guards of `cmake/p3/910-x64-guards.cmake` run before `p3pc` links, as for win64 and Android (docs/p3/WINDOWS.md "x64 guards"):

| guard | Linux x86-64 |
| --- | --- |
| census (`config/port64l_census.txt`) | see [The census](#the-census) |
| no FMA | `fail` (zero fused instructions in the rewritten mirror, the library and the port's objects) |
| UB (`uninit_guard.py`, `fall_off_guard.py`) | `warn`, like Android's, until `config/uninit_expected.txt` has been reviewed against this compiler |
| CRT | `report` |
| seam (`p3_seam64`), alias rows, rwclean seam, abi, arity, literals | `fail` on a finding, as on every 64-bit target |

The reviews that read the compiled source text (`check_abi` 20 findings all in `config/abi_ledger.tsv`, `check_translation_arity`, `check_literals`, `rwclean_seam_abi`: 416 findings, 1 accepted, 0 to fix, as on win64) are the same on every target; the seam checkers and `check_alias_rows`
(`tools/p3/check_alias_rows.py` read only the COFF form of a linker alias before this target: on an ELF object it counted 0 aliases and could not fail; it reads the ELF x86-64 form now) run against `gen/obj64l/abi.json`. The CRT guard finds nothing here (the retail `asinf` it named on its first win64 run
has a native body now); `audit_ronly.py` (class 28: host data symbols that C reads and nothing writes) has nothing to read: the tables step of a 64-bit target makes **0 absolute data symbols** (retail data is reached through `p4_g2h` in the guest block).
`P3_CHECK_BOUNDS` and `P3_CHECK_RETURNS` are the i386 / win32 checks (the first always compiles for Linux i386 with the image's clang, whatever the target; the second reads the win32 front-end
command lines): they do not run for a 64-bit target.

## The census

`config/port64l_census.txt` is the rewriter's rule counts per unit for this target (409 units, clang 19.1.7, `python tools/p3/gen_x64_config.py --build <build dir> --linux-clang /usr/bin/clang` rewrites it from a build of the
default configuration). It was reviewed against the two baselines of the targets that are proved already (`python tools/p3/census_compare.py config/port64l_census.txt config/port64w_census.txt`, the same against `port64android_census.txt`):

* **Against win64 (clang 23, LLP64, Windows x64 ABI): equal in 407 of 409 units once the compiler's own counts are set aside.** Those are `skipped:macro-or-foreign` (2 per unit for clang 18 and 19, 4 for 23: a header's declarations) and `addr-of-local-array`
  (3 units differ by 3 to 11 applications: `rwcore.c` 3,533 against 3,522, `h_dbprt.c`, `mt_evtMisc.c`; clang's AST of the same array locals), which move with the compiler's major; `layout-asserts` (85,481), `record-without-oracle` (9,123), `abi-partial-row`,
  `thunk-naked` (124) and `thunk-forward` (1) are win64's numbers exactly. The two units that differ otherwise are the two things LP64 System V does differently from Windows x64: `fclFacility.c` `indirect-call-float-struct-packed` 1 against 0 (a by-value
  struct of two floats goes in `xmm0` here, as in AAPCS64, and in one integer register on Windows x64: the call through a function-pointer type is packed, the same fix as for arm64) and `adx_errs.c` `signed-offset` 1 against 0 (`long` is 8 bytes here:
  Android has both).
* **Against Android (clang 18, AArch64, bionic): 74 units differ on rules that are the architecture's**: `float-to-unsigned-via-s64` (562 applications in 65 units, AArch64 only: x86-64 converts a float to an unsigned type through a signed
  64-bit integer by itself, as the EE does, so this target and win64 have none), `thunk-naked` against `thunk-forward` (15 units: the x86 thunk is a `jmp`, the ARM one a call) and `abi-partial-row` (`cri_adx.c`); the rest is the compiler major again.
* 0 constructs the rewriter does not handle; no rule fires here that does not fire on win64 or Android.

The census check is `report` by default (the counts move with every change of the mirror, the ABI table or the rewriter; a reviewer refreshes the baseline) and says "unit not in the baseline" for every unit on a compiler major the file has no section for.

## Proof

All measured 2026-12-11 on the maintainers' build hosts (<build-host>, <shared-host>: the `p4pc-ci` image, clang 19.1.7; Debian 13's x86_64 SDL3 3.2.10 and FFmpeg 7.1.1; Mesa 25.0 llvmpipe) with `tools/p3/matrix.py`
(evidence `<evidence>/`, one directory per run; the commit under test is `b90c1bedd`, feat/linux-x64, tree `49deb34f77`).

* **The full matrix, four targets** (`matrix-all/`: `--set all`, 103 routes: story, facility, daily, field, ui, pictures, and the new `cfg`, `fps` and `wide` sets; Linux i386, win32 and win64 under Wine, Linux x86-64; 410 runs in 4,288 s at `--jobs 5`):
  **every run ends as its row says (`exit 0`, `exit 3` for `slrev`, `exit 6` for `gc`, by design), 0 `TRAP` lines in 410 runs, and on every route that has no known exception the four targets are identical:
  the same steps in the same order, `compare.py` largest flip difference 0, every `[state ...]` line equal, the PCM hash of all the audio the run renders equal.** The numbers of the smoke routes are the old ones: `ng` 74 steps, 53,529 flips,
  audio `e261520cc756...`; `visit` 28 steps, 5,410 flips, `e09594fbdab7...`; the longest, `gc`, 150,506 flips, `0d2a5135c4f5...`; `fps60` (the 60 Hz field mode) ends at flip 1,718 on all four, `ng169` (16:9) at 53,529 as the 4:3 run.
  The exceptions, listed as KNOWN by the matrix:
  * `cfgshort`, `cfgtesc`, `cfgtitle` (Config screen routes with a **`key` step**, a host key event): the flip the event lands on varies by a few flips **from run to run on every target** (`cfgshort` ended at flip 1,586, 1,582 and 1,583 on Linux i386 in three runs, 1,581, 1,582 and 1,586 on Linux x86-64; `cfgtesc` 621, 618, 625 on i386),
    so these routes cannot be equal across targets; each ends with `exit 0` and 0 `TRAP` on all four. `cfgcamp`, `cfgctrl`, `cfgsupp` (no `key` step) are identical across the four.
  * `pic1`, the first battle's pictures (below).
* **The other targets did not change.** The same commit against `origin/main` (`df67e2592`) with the same tools: **win32 and win64: the executables have the same sha256** (`c68a97d15d34...`, `085a37579991...`); **Android arm64: `libmain.so` has the same sha256**
  (`da503e61c2e1...`, 29,841,688 bytes, `rbuild.sh --android` of each commit); **Linux i386**: the files differ in the GNU build id and in 384 bytes of `.debug_line` (the MD5 of source files, which the compiler cache of the build host decides: two hosts built the
  same tree to two different files, the same host built control and commit to the same file), and are **identical after `llvm-objcopy --strip-debug --remove-section .note.gnu.build-id`** (sha256 `ea420e27a9d4...`; `size`: text 7,892,572, data 255,742, bss 5,792,164 in both), the comparison docs/RELEASING.md makes for a Linux executable.
  The commit changes no file of the game's source (`src/`, `include/`, `overrides/`, `config/` but the new census): `cmake/p3/*` (the new branches), `tools/` (the matrix, the alias-row check, `gen_port.py`'s object filter, `p4rw_bind.py`'s directory pattern) and documents.
  (`matrix-smoke-ctl2/`, `matrix-smoke-ctl-lx-cold/`, `byte-identity.txt`.)
* **The first battle's pictures** (`pic1`, `pictures-first-battle.route`, 7 shots, <picture-host>'s Radeon at `P4PC_TURBO=1`): Linux i386 and Linux x86-64 differ by **one level in a few pixels** (`battle-over`: 0; `hall-night-4-9` 51 px; `ng-lounge-4-7` 70; `lounge-4-18` 87; `battle-wheel` 128; `ng-sheet` 526;
  `ng-school-lobby` 7,094 of 286,720, 2.5 %; the largest channel difference is 1 everywhere). It is **not the game and not the port's own code**: both builds draw the same 374 draws of flips 53,509-53,511 (`P4PC_DRAW_LOG`, identical text), their state lines and audio are equal,
  each build repeats itself pixel for pixel (i386 against i386, x86-64 against x86-64), and building the port's sources with `-ftrivial-auto-var-init=zero` changes nothing (no uninitialised local). It is the **GL driver**: the game thread runs in the EE's float mode (MXCSR round toward zero, flush to zero) and Mesa's CPU-side float code
  runs on that thread: the 64-bit Mesa's is SSE, which the mode truncates; the 32-bit Mesa's is x87, which it does not touch (with `P4PC_EE_ROUNDING=near` the i386 pictures do not change at all, 0 pixels in 7 shots, while the x86-64 ones move, `ng-school-lobby` from 7,094 differing pixels to 39). What is left in that mode
  (39 to 526 px at one level) is the rest of the x87 against SSE difference in the two drivers. The Windows x64 builds have shown one-level picture differences against the i386 builds before, with identical draw inputs (docs/p3/RWCLEAN.md "the x64 pictures fall into two classes"; UPSTREAM.md "Measured for the 2026-12-04 import"); the matrix lists `pic1` for `l64` as KNOWN and compares the shots pixel for pixel
  (`matrix-pic1/`, `matrix-pic1-nofma/`, `pictures/`).
* **A clean build of the pushed commit** (`4d4ca9d4e`, a fresh build home on <shared-host>, no compiler cache and no generated-output cache, `ninja -j2`: 771 s; the x64 guards run: census `ok` against `config/port64l_census.txt`, no-FMA 0 fused of 29,900 float instructions, UB, CRT): the executable has the sha256 of the one the matrix ran,
  `eb951fa74739429a...` (25,564,856 bytes): the build is reproducible across homes, hosts and tree states. `prepush.sh` (the full guard, 4 targets, smoke set) on that commit against `df67e2592`: **PREPUSH PASS**, vs control identical (`prepush-4d4ca9d/`).
* **The package, run in clean containers** (headless smoke route `newgame-4-18-exit.route` from the unzipped zip, `SDL_VIDEODRIVER=offscreen` and under Xvfb: 74 steps, exit 0 at flip 53,529, 0 `TRAP`, audio `e261520cc756...`): Debian 13, Ubuntu 24.04, Fedora (latest) and Arch (latest) with only the packages of
  QUICKSTART.txt; Arch with its own SDL3 3.4.22 (`libSDL3.so.0` deleted from the package folder) too. The zip is `tools/p3/release/package.sh --target linux-x64` of the clean build's `p3pc` and the libraries of `ci/win32/build_deps.sh <prefix> /usr x86_64-linux-gnu` (7,527,526 bytes, sha256 `fd2981184d4d...`; `package-tests/`). docs/RELEASING.md section 3 says how a release tests it.

## Runtime requirements

The executable needs glibc 2.38 or newer (`fmod@GLIBC_2.38`, `hypotf@GLIBC_2.35`, `__libc_start_main@GLIBC_2.34`; the four libraries of the package add nothing newer: `package.sh` measures it) and, of the system, the graphics stack
(OpenGL ES 3.0 or OpenGL 3.3: Mesa or the NVIDIA driver), the X11 or Wayland client libraries and an audio server's client library, which SDL3 loads with `dlopen` and which any desktop installation has. The packages by distribution are in the
package's `QUICKSTART.txt`; each list was installed in a clean container (Debian 13, Ubuntu 24.04, Fedora, Arch) and the zip run in it. A missing `libxi6` made SDL3 3.2.10's X11 driver crash at the start (rip 0, in the
XInput2 code, with the game's New Game route started under Xvfb in a container that had no `libxi6`, `libxcursor1`, `libxfixes3`, `libxrandr2`, `libxss1`, `libxkbcommon0`): the lists name them.

## RecompLauncher

The launcher (github.com/elripalda/RecompLauncher, `src-tauri/src/assets.rs`) picks the file of a release by the words of its name: `recomplauncher.json` has no platform or architecture field (`system.linux` has `glibc` and `graphics`). On Linux it
gives +50 to a name with a system word (`linux`), +20 to the processor's (`x64`, `x86_64`, `amd64`), +8 to a zip: `Orpheus-v0.3.2-linux-x64.zip` scores 78 and `Orpheus-v0.3.2-linux-i386.zip` 58, so a 64-bit Linux gets the x64 zip and the
i386 one stays in the "Change Build" list; an update moves a player who had the i386 package to the x64 one (no choice ties, no second form, nothing picked by hand). Keep the names. The package's `recomplauncher.json` carries `system.linux.glibc` 2.38
(measured by `tools/p3/release/package.sh` on the public tree; the i386 package keeps 2.41).
