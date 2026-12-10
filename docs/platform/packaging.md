# Release packaging

[Playing](playing.md) · [Settings](settings.md) · [Saves](saves_memcard.md)

Packages contain no game data. Players supply their own NTSC-U PS2 disc image.
Build from a clean committed checkout, in the `p4pc-ci` container ([BUILDING.md](../../BUILDING.md)).
The `build` workflow (`.github/workflows/build.yml`) runs the desktop packagers on every push to `main`
(artifacts `p4pc-*`). **A release is cut with the sync:** `sh tools/public_sync.sh --tag vX.Y.Z [--wait]` pushes
`main` and the tag in one atomic push, so the build of `main` has the tag in `git describe` and labels every
package `vX.Y.Z` (file names and `VERSION.txt`). The tag's own run builds nothing: its release job waits for the
green `main` run of the same commit (failing with the run's address when there is none), checks that each of the
four packages is named for the tag and that its `VERSION.txt` says the tag and the tag's commit, and attaches
them to the release. A tag pushed any other way, on a commit `main` built without it, is refused with that
reason: nothing labelled `v0.1.1-3-g1234567` can be released.
The CI images are cached in the container registry, keyed by a hash of `ci/Dockerfile` and `ci/win32/`
(`ghcr.io/<owner>/izanagi-ci`); change one of those files and the next run builds and pushes the new image once.

Every package carries the committed `mods/` tree (bundled mods, present but
disabled) where the game's `SDL_GetBasePath()` points: beside the exe on Windows,
`usr/bin/mods` in the AppImage, `Contents/Resources/mods` in the macOS app. The
Android APK and AAB carry the same tree as `assets/mods` (staged by
`tools/android_ci_run.sh`) and the app unpacks it on its first start after an
install or update ([bundled mods](https://github.com/Raikaru/Izanagi/blob/main/docs/modding/files.md)).

## Windows

`sh tools/package_win_local.sh [--build DIR] [--out DIR]` builds `p4pc64w.exe` and creates
`<out>/p4pc-win64-<version>.zip` (default `dist/`; `<version>` is `git describe --tags --always --dirty`):
the exe, the SDL3 and LGPL-only FFmpeg DLLs it loads, `p4mod.exe` (the modder's CLI,
[p4mod](https://github.com/Raikaru/Izanagi/blob/main/docs/modding/p4mod.md)) with the `p4.d.luau` and `p4mod-capabilities.txt` it reads, `README.txt`,
`THIRD_PARTY_NOTICES.txt`, `licenses/`, the Luau source, the FFmpeg source tarball and build recipe in `source/`,
and `VERSION.txt`. Before it zips, it checks that both exes import only system DLLs and the shipped ones, and runs
`tests/ffmpeg_license_test.c`
under Wine against the shipped FFmpeg DLLs with `P4PC_REQUIRE_LGPL=1`.
`P4PC_ISO=<your disc image> sh tools/package_smoke.sh <zip>` boots a package on a
Windows machine the way a player starts it (Git Bash), hidden and with scripted input.

## Linux

`sh tools/package_linux_local.sh [--work DIR] [--out DIR]` builds the x86_64 release with SDL3 and an
LGPL-only FFmpeg, then creates `<out>/p4pc-linux64-<version>.AppImage`. Debian 13 / glibc 2.41
is the baseline, not Ubuntu 22.04. Mesa or the player's vendor driver is supplied
by the OS; it is not bundled. AppDir follows `usr/bin`, `usr/lib`, desktop-entry
and hicolor-icon conventions. The icon is port-owned, not extracted game art.
The host-side packer is the checksum-verified appimagetool 1.9.1 release,
cached under its versioned name rather than the mutable continuous build.

Make the file executable and run it. Without FUSE, use
`./p4pc-linux64-<sha>.AppImage --appimage-extract-and-run`. To replace FFmpeg,
extract with `--appimage-extract`, replace ABI-compatible `squashfs-root/usr/lib/`
objects and run `squashfs-root/AppRun`. Complete FFmpeg/SDL sources and the build
recipe are in `usr/share/p4pc/source`; notices and licences are in the AppDir.
`usr/bin/p4mod` and its two data files sit beside the game; `AppRun p4mod ...` (the AppImage with
`p4mod` as its first argument) runs it instead of the game.
The launcher does not override XDG paths: settings, saves and logs remain under
`$XDG_DATA_HOME/p4pc/Persona4/` (default `~/.local/share/Orpheus/Persona3FES/`).

An arm64 Linux package needs the AArch64 run environment (`ci/Dockerfile.a64`); the
packager builds x86_64 only.

## Android

`tools/p3/remote/rbuild.sh --apk --release` ([Android](android.md)) builds the unsigned arm64-v8a release APK (R8-shrunk, JNI callback names kept) on a build host and fetches it to
`<remote>/out/<home>/orpheus-release.apk`. The APK Gradle writes is already zip-aligned; sign it with your own release key (`apksigner sign` then `apksigner verify`, from the
SDK's build-tools) with `tools/p3/android_sign.py`, which takes the key's location from `ORPHEUS_ANDROID_KEYSTORE` / `ORPHEUS_ANDROID_KEYPASS_FILE` and `apksigner.jar` from
`ORPHEUS_APKSIGNER`. Keep the keystore and its password outside the repository and back them up: a later release must be signed with the same key to update an installed one (the maintainer's key:
docs/platform/android.md "Releasing"). A debug APK (`--apk`, `io.github.raikaru.orpheus.debug`) is signed with Gradle's debug key and is for testing.

The version is `git describe --tags --always` and the commit count (`ORPHEUS_VERSION_NAME` / `ORPHEUS_VERSION_CODE` override), so it increases along the release branch. Native libraries are
stripped in the APK; keep the exact per-release `libmain-arm64-v8a.so` (unstripped) and `symbols-arm64-v8a.tar.gz` the build writes beside it, and never symbolicate a crash against a newer
build: `llvm-addr2line -f -C -e libmain-arm64-v8a.so <offset>` or `ndk-stack`.

The APK contains notices, licence files, the complete unmodified SDL3 and FFmpeg source archives and the recipe that built them (`ci/android/build_deps.sh`). FFmpeg is linked dynamically:
the libraries are separate ELF objects in `lib/arm64-v8a`, and modified ones can be repacked and signed with the player's own key.

Windows, Linux and Android packaging also stages Luau and inherited Lua MIT
notices, plus the exact vendored Luau sources and local patches. The notices
describe Luau and the C++ runtime conditionally: a build before game linkage
need not contain them. `source/runtime-provenance.txt` (under
`usr/share/p4pc/` on Linux and `assets/` on Android) records the actual build
toolchain, hashes of its static runtime archives, and source provenance.
Linux records Debian source-package and `Built-Using` information for
libstdc++/libgcc; Windows records llvm-mingw/LLVM; Android records the NDK
revision and Android LLVM source/cherry-pick information. GCC runtime-exception
and LLVM libc++ notices accompany the corresponding platform packages.

### Automated phone tests

The debug build installs as **Orpheus Debug**, `io.github.raikaru.orpheus.debug`: its files, settings, saves and picker grants are separate from a release install, which no test touches.
`tools/p3/android_run.py` installs it, puts the disc image and a route in the app's own media directory (`/sdcard/Android/media/<package>/files`, reachable by adb and the app without a
storage permission), runs the route with the same environment as `tools/p3/remote/rrun.sh` and brings the log back; `tools/p3/android_compare.py` compares it with a desktop run.

## macOS

`sh tools/package_macos.sh [--deps DIR] [--build DIR] [--out DIR]` runs on a Mac and packages that Mac's
architecture: `p4pc-macos-arm64-<version>.zip` on Apple silicon, `p4pc-macos-x86_64-<version>.zip` on Intel.
Each holds `Persona 4 PC.app` (the 64-bit player as `Contents/MacOS/p4pc`; SDL3, the LGPL-only FFmpeg and
ANGLE in `Contents/Frameworks`, found through the run path `@executable_path/../Frameworks`), `README.txt`,
`THIRD_PARTY_NOTICES.txt`, `licenses/` (with Chromium's notice file for ANGLE), the Luau source and the FFmpeg source tarball and build recipe in `source/`. It checks
every Mach-O's load commands, runs the FFmpeg licence check against the bundled dylibs, signs ad hoc and verifies
the signature. ANGLE/Electron licence texts are fetched at packaging time from the SHA-pinned Electron zip and shipped in the macOS package; they are not committed to this repository. There is no Developer ID: the README tells players how to get past Gatekeeper the first time.
Settings, saves and logs are in `~/Library/Application Support/Orpheus/Persona3FES/`. Details: [macOS](macos.md).

## Native crash logs

Linux, macOS and Android handle SIGSEGV, SIGBUS, SIGILL, SIGFPE and SIGABRT. A crash writes
`p4pc-crash.log` beside the existing log: Linux's and macOS's `orpheus.log`, Android's `boot.log`
in the app's internal files directory. It records signal/code, fault address,
registers, instruction/module offset, a native stack and the same guest address /
coroutine guard-page note as Windows. Android additionally writes tag `p4pc` to
logcat, and the next launcher visit offers **Export logs** (a zip of the crash log,
`boot.log`, the previous logs, the settings without paths and the device facts: the internal
files directory is not reachable otherwise). Normal startup does
not truncate it. Automated tools may select a private `P4PC_LOG_FILE`. A player run's report
begins with a `p4pc: context:` line (build, area, time) set by the diagnostics
([diagnostics](diagnostics.md)).

An alternate signal stack protects the game thread's report from stack exhaustion.
The minimal first record uses `write`; libc backtracing and symbol lookup are
best-effort after heap corruption (not async-signal-safe guarantees). A second
fault cannot recursively overwrite the report. Crash exit is `128 + signal`.

`tests/crash_log_test.c` is a standalone deliberate-fault binary linked to the
production OS and guest layers, never a game crash switch. Build it with
`-DP4_GUEST64 -DP4_GUEST_CHECK -ffunction-sections -fdata-sections`, `os_posix.c`,
`guest.c`, `-Wl,--gc-sections -ldl`; Android also needs `-llog`. Run each signal in
a separate process with `<private-dir>/boot.log <signal-number>` and retain the
crash file before the next case. SIGSEGV accesses an inaccessible guest address,
so the fixture also exercises real guest context reporting.

## Qualification (2026-10-27)

Revision `468650dd`: the qualified packages were the x86_64 AppImage
(40,749,560 bytes), aarch64 AppImage (40,725,000 bytes), signed arm64 APK
(39,839,171 bytes), signed AAB (31,890,440 bytes), native symbol archive and
R8 mapping. APK v2/v3 signatures verify; versionCode is 618. Its public signing
certificate SHA-256 is
`aeb1172b1fa4566562be778772a6bafe7e5e4665b3dc1b2c4ac001ab9738fe7d`.
The AAB verifies with the expected self-signed-certificate warning. Inspection
confirmed stripped APK code, matching symbol/line sections outside it, and bundled
corresponding sources/notices (aapt removes SDL's outer gzip wrapper).

The x86_64 AppImage ran in a fresh `debian:stable-slim` container with only Mesa
runtime packages added; no CI libraries or extracted ELF were mounted:

```text
first-run: requests own disc image PASS
AppImage: extracted own-disc executable, real title offscreen, exit=0 PASS
menu harness: real title selector is ready
menu harness: native settings check title: PASS
```

The arm64 AppImage also passed this real-title script in a clean arm64 Debian
container under explicit `qemu-aarch64-static` (734.84 seconds including setup,
1200-second game budget). Native ARM desktop hardware was not exercised. The host
binfmt mask rejects AppImage's `AI` ELF padding, so cross-architecture tests must
invoke QEMU explicitly rather than changing the shipped AppImage.

On the locked Galaxy S20+ (Android 13), the non-debuggable release selected the
ISO through the actual Storage Access Framework picker, reached the real title,
read the restored `resolution=scale:1` INI, and imported one real PSV from the
media inbox. LOAD GAME then restored field 7:2 on 04/11 and exited 0. All 87
original sandbox files and all 63 original media files were restored byte-exact;
post-release hashes confirmed every original sandbox file still unchanged.
The imported 171,112-byte save also matched its source SHA-256. The release was
left running at the title with scripted input and silent audio; relaunch normally
for player input/audio.

All five fatal-signal fixtures passed on Linux and the phone (exits
139/135/132/136/134). The standalone Android binary also wrote under the real
app UID into `files/p4pc-crash.log`; the release launcher's next-launch notice
was observed. These are real fixture excerpts, not game fault switches:

```text
Linux:   p4pc: CRASH signal 11 code 2, fault address 0x7f14deadbeef
Android: p4pc: CRASH signal 11 code 2, fault address 0x72deadbeef
Both:    p4 guest fault: access on guest address 0xdeadbeef
Android: p4pc:   frame 2: 0x59af1fae30 (/data/local/tmp/p4pc-crash-test+0x3e30)
```

