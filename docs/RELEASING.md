# Releasing Orpheus

How a release is cut, written from the first one (v0.1.0). A release is three zip packages (Windows x64, Windows i386, Linux i386), `SHA256SUMS.txt` and release notes,
attached to a GitHub release of [Raikaru/Orpheus](https://github.com/Raikaru/Orpheus/releases). Players download it ([README](../README.md#download-and-play)); they never build.
Every release before 1.0 is marked **pre-release**.

The rule that makes a release trustworthy: **the binaries are built from the public tree** (a clean clone of the commit that gets the tag, the two public inputs of
[BUILDING.md](../BUILDING.md), nothing of the maintainers' setup), **the packages that are tested are the packages that are published**, and nothing from the game disc is in them.

## 0. Decide

- The commit: the head of the public `main`, which is the verified tree (the maintainers' sync notes). Nothing is built from a working branch.
- The version `vMAJOR.MINOR.PATCH` (`v0.1.0` was the first). The README's status section and [docs/QUICKSTART.txt](QUICKSTART.txt) must say what is true of this commit (what works, what has been
  played, the known gaps); fix them first and sync, because the zips carry QUICKSTART.txt and the notes are written from the status.
- The build inputs are exactly the commits of BUILDING.md (Persona 4 decompilation `3a281400`, Izanagi `5aea509f`). When one moves, the maintainers re-prove that the public input builds the same
  executables as the pinned private one (the sync procedure's "Izanagi pins" step) before the move reaches BUILDING.md.

## 1. Build the three targets from a clean clone

On a Linux machine with the `p4pc-ci` image ([BUILDING.md](../BUILDING.md); `localhost/p4pc-ci` on the maintainers' build hosts, run with `--cpus=2`, nice, `ninja -j2`):

```sh
git clone --recurse-submodules https://github.com/Raikaru/Orpheus.git orpheus && git -C orpheus checkout --detach <commit>
git -C orpheus submodule update --init       # the decomp: the commit the gitlink names
# p4pin and izroot exactly as BUILDING.md says ("The RenderWare inputs")
export P4PC_BUILD_VERSION=v0.1.0              # the release's name, at configure time
cmake -S orpheus -B build-lx -G Ninja -DCMAKE_C_COMPILER=clang -DP3_P4RW_DECOMP=$PWD/p4pin -DP3_P4RW_IZANAGI=$PWD/izroot && ninja -C build-lx -j2 p3pc
cmake -S orpheus -B build-w64 ... toolchain-win64.cmake ... && ninja -C build-w64 -j2 p3pc
cmake -S orpheus -B build-w32 ... toolchain-win32.cmake ... && ninja -C build-w32 -j2 p3pc
```

(the full command lines are in BUILDING.md). A release build is the default build: no debug or trace option, the update check off by default (`[updates] check = 0`), heap zero-fill on.
**Write down** the commit of the Orpheus clone, of the decomp submodule, of the two inputs, the image id (`podman image inspect`), the compiler versions and every command: they go into the release
notes' "Built from" paragraph and `VERSION.txt` carries the Orpheus commit. Build on a host nothing else is using (one build at a time); a cold build is 10 to 15 minutes (Linux), 10 (win32) and
25 (win64) at `-j2`.

The Windows executables can equally be built natively on a Windows PC (Git Bash, llvm-mingw 20261006: [docs/p3/WINDOWS.md](p3/WINDOWS.md); the maintainers' `tools/p3/local/lbuild.sh` is that build with a compiler cache);
the v0.1.0 Windows packages were. Either way the inputs, the commits and `P4PC_BUILD_ID` / `P4PC_BUILD_VERSION` are the same, and **the build id must be the release's: a build directory that was configured for an
earlier commit keeps its old id until CMake is re-run** (check `p3pc --version` on the result: it prints the release and the first 12 hex of the commit).

The Windows packages take the four DLLs (`SDL3.dll avcodec-61.dll avutil-59.dll swscale-8.dll`) from the prefix that `ci/win32/build_deps.sh` made (SDL3 3.2.10, FFmpeg 7.1.1 with the LGPL-only
configuration and `ci/ffmpeg-7.1.1-hca-window-alignment.patch`): `/opt/p4win32` and `/opt/p4win64` in the image, `tools/p3/win/setup.sh`'s `p4win32` / `p4win64` on a Windows PC. Record their sha256 in the notes.

## 2. Package

`tools/p3/release/package.sh` makes one zip per target from the build's executable (in the container: it needs `llvm-strip`, `strip`, `python3`):

```sh
package.sh --target windows-x64  --version v0.1.0 --exe build-w64/p3pc.exe --dlls /opt/p4win64/bin --out dist --symbols dist/symbols
package.sh --target windows-i386 --version v0.1.0 --exe build-w32/p3pc.exe --dlls /opt/p4win32/bin --out dist --symbols dist/symbols
package.sh --target linux-i386   --version v0.1.0 --exe build-lx/p3pc                              --out dist --symbols dist/symbols
( cd dist && sha256sum Orpheus-v0.1.0-*.zip > SHA256SUMS.txt )
```

Each zip is one folder `Orpheus-<version>-<target>/`: the executable (debug info stripped; the unstripped one is kept in `dist/symbols/` under the build id, to resolve the addresses of a crash
log; not published), the DLLs (Windows), `QUICKSTART.txt`, `LICENSE`, `NOTICE`, `THIRD_PARTY.md`, `LICENSES/`, `third_party/licenses/`, `third_party/miniz/LICENSE`, `VERSION.txt` and, for Windows,
`source/` (the FFmpeg recipe and patch: the LGPL's replace-the-library condition). The script refuses a Windows executable that imports a DLL it does not ship (no MinGW runtime DLL).
**No game data**: the package holds nothing from the disc, and `package.sh` copies nothing outside the repository and the build.

## 3. Test the packages as a player would

On a machine or container without the build setup: unzip each package into an empty directory, point the program at the disc image, and run it from there.

- **Linux:** a fresh Debian 13 container with only what QUICKSTART.txt tells a player to install (`debian:trixie-slim` plus those packages; add Xvfb to stand in for a desktop when the player path, with no test
  variable, is to be run: settings file, log files). **Windows x64 and i386:** natively on a Windows PC, unzipped into an empty folder, through `tools/p3/local/lrun.sh --bin <unzipped p3pc.exe>` (hidden window, silent,
  soft stop, one game at a time: [docs/p3/LOCAL-RUN.md](p3/LOCAL-RUN.md)); Wine 10 on a Linux host ([docs/p3/REMOTE.md](p3/REMOTE.md) "Windows exes under Wine") is the fallback. The only files are the zip's.
- Headless smoke routes from the unzipped files, `P4PC_TURBO=2 P4PC_INPUT_STATE_LOG=1 P4PC_INPUT_SCRIPT=<flattened route> P4PC_AUDIO_HASH=<file>` with the disc image: `newgame-4-18-exit.route` (New Game
  to the lounge on 4/18 with the first battle: **74 steps, 53,529 flips, 0 `TRAP` lines, exit 0, audio PCM sha256 `e261520cc756...`**) and `tartarus-4-22-visit-exit.route` from the fixture
  `tartarus-entrance-4-22` (28 steps, 5,410 flips, audio `e09594fbdab7...`). They must be the same on all three targets, and equal to the proof matrix's numbers
  ([docs/p3/REMOTE.md](p3/REMOTE.md)). A change of game behaviour moves these numbers: then they are updated here, from the matrix, in the commit that moved them.
- The command line of the Windows executable (`--version`, `--help`, `--import-save` with `P4PC_SAVE_DIR` pointing at a scratch folder; its text goes to a file: `> out.txt 2>&1`): it has no console.
- A visible window is **not** part of the routine test: it opens on a person's desktop. If one is wanted, ask the machine's owner first, use the same soft stop as `lrun.sh`, and keep it short. The first-run
  flow (the file dialog for the disc image) cannot be scripted; a maintainer does it once by hand on a Windows PC they own.
- Read QUICKSTART.txt against what you saw: the data folder, the log, importing a save (`--import-save`), the settings keys.

Anything missing or crashing is fixed in the packaging (`package.sh`, QUICKSTART.txt) or in the tree (a new sync, and a new build: the tested packages must be the published ones), and the test is repeated.

## 4. The notes, the tag, the draft

The release notes say what the README's status says and no more: what works, what has been played (and how: scripted routes, imported saves), the known gaps, the experimental options (`video.aspect` 16:9 and
`video.resolution` above native are experimental; a 60 fps mode does not exist yet), that you bring your own disc image and that no game data is included, the SHA-256 sums, and the "Built from"
paragraph (commits, image, compiler). Keep the file in the maintainers' work area; it is not part of the repository.

```sh
gh release create v0.1.0 --repo Raikaru/Orpheus --draft --prerelease --target <the public main commit that was built> \
   --title "Orpheus v0.1.0 (pre-release)" --notes-file notes.md \
   dist/Orpheus-v0.1.0-windows-x64.zip dist/Orpheus-v0.1.0-windows-i386.zip dist/Orpheus-v0.1.0-linux-i386.zip dist/SHA256SUMS.txt
```

A draft has no tag yet: GitHub makes the tag `v0.1.0` on `--target` when the draft is published. (`--target` is the public `main` commit the maintainers publish from: the commit the binaries were built from, or a
later one that differs from it in documentation only; the notes say which. Every zip's `VERSION.txt` and `--version` name the commit it was built from.) **Publishing is the maintainer's act** (a draft is private to the repository's writers): check the draft's
files against `SHA256SUMS.txt` (download them again), read the notes once more, then `gh release edit v0.1.0 --draft=false` (or the web page). After publishing, `git fetch --tags` and check that the tag is on
the commit the binaries were built from (`git rev-parse v0.1.0^{commit}`; it is also in each zip's `VERSION.txt`).

**The update check** ([docs/platform/diagnostics.md](platform/diagnostics.md)): off by default; when a player turns it on it reads `releases/latest`, which GitHub answers with the newest release that is
neither a draft nor a pre-release. So while every release is a pre-release the check finds nothing, and it starts to say "a newer release exists" with the first release that is not marked pre-release.

## 5. Could GitHub Actions do the building? (assessment, nothing added)

Feasible, and cheap, but not added: a workflow can only be shown to pass by running it on GitHub, and this one has not been run.

- **What it needs is all public.** The Persona 4 decompilation, Izanagi and the p3fes-decomp submodule are public repositories, `ci/Dockerfile` (with `ci/win32/build_deps.sh` and the FFmpeg patch) makes the same image the
  maintainers build in, and the clean RenderWare layer is in the repository. No secret and no private input.
- **Izanagi already runs the same recipe there.** Its `build.yml` (public) builds the `p4pc-ci` image once per hash of `ci/Dockerfile` and pushes it to ghcr.io (a run that finds it takes 0.2 minutes), then builds in
  parallel jobs with ccache and the generated-output cache restored: "Windows x64 (build, Wine tests, package)" 18.4 minutes, "Linux i386 host (build, test)" 7.6 minutes, whole run about 30 minutes (run 47860685998,
  2026-12-07); a tag run attaches the packages of the green run of the same commit to the release. The runners are the hosted `ubuntu-24.04` (4 vCPU, 16 GB, 14 GB free disk: the image and a build fit, the workflow
  frees the runner's preinstalled toolchains), the job limit is 6 hours, the repository's cache space 10 GB.
- **Cost.** Free for a public repository (hosted-runner minutes and release storage are not charged). Time: a cold first run builds the image (an hour on a 4-vCPU runner) and then the three targets in
  parallel (Orpheus cold at `-j2`: Linux 12 minutes, win32 about 10, win64 about 25; more cores shorten it), so about 1.5 hours for the first run and 30 to 45 minutes with warm caches.
- **What it cannot do: the tests that need the game.** There is no disc image on GitHub and there must never be one. A workflow can build, package, checksum and check that the executables start and print
  `--help` (under Wine for Windows); the smoke routes and the windowed check of section 3 stay with the maintainers, who run them on the draft's files before publishing.
- **Identity.** An executable built there is not byte-identical to one built on the maintainers' hosts unless the image is the same (a rebuilt image gets newer Debian packages); the game state is the same
  (the proof matrix, docs/p3/REMOTE.md), but the published packages must be the tested ones, so the packages of one run are tested and published as they are.
- **Shape of a workflow to add:** `release.yml`, `workflow_dispatch` with the version and the commit as inputs; job `image` (build or pull the image for the hash of `ci/`); jobs `lx`, `w64`, `w32` that clone the two
  inputs, build as in section 1 and run `package.sh`; job `draft` that downloads the three zips, writes `SHA256SUMS.txt` and runs `gh release create --draft --prerelease --target $commit`. Needs
  `permissions: contents: write` for that job and Actions enabled for the repository. Try it on a branch first; it counts as shipped when a run passes, and then the maintainers test its draft as in section 3.
