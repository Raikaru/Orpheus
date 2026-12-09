# Building Orpheus

Orpheus builds `p3pc`, a native executable, from the Persona 3 FES decompilation (the `decomp` submodule) and this repository's platform layer.
**Building needs no game files.** To run the result you need your own disc image ([docs/bring_your_own_iso.md](docs/bring_your_own_iso.md)).

| Target | How | Status |
|---|---|---|
| Linux i386 (`p3pc`) | clang 19 with the 32-bit libraries, below | the primary target |
| Windows i386 (`p3pc.exe`) | cross or native build with llvm-mingw, [docs/p3/WINDOWS.md](docs/p3/WINDOWS.md) | works, same game state as Linux |
| Windows x64 (`p3pc.exe`, 64-bit guest-memory model) | `cmake/toolchain-win64.cmake`, [docs/p3/WINDOWS.md](docs/p3/WINDOWS.md) "x64" | works, same game state as Linux |

## What you need

- CMake 3.20+, Ninja, Python 3.11+ and git.
- clang 19 (the host C compiler for Linux; the Windows builds use llvm-mingw, see below).
- Linux: the 32-bit multiarch development libraries for SDL3 and FFmpeg (`/usr/lib/i386-linux-gnu`: `libSDL3.so`, `libavcodec.so`, `libavutil.so`,
  `libswscale.so`) and the 32-bit glibc (`libc6-dev-i386`). Debian trixie works; `ci/Dockerfile` is the image the maintainers build in.
- Windows: Git for Windows, llvm-mingw, SDL3 and FFmpeg DLLs: `tools/p3/win/setup.sh` fetches and builds them ([docs/p3/WINDOWS.md](docs/p3/WINDOWS.md)).
- The two **RenderWare inputs** below, for a build that can draw.

## Linux

```sh
git clone --recurse-submodules <this repository> orpheus && cd orpheus
# an existing clone: git submodule update --init decomp
cmake -S . -B build -G Ninja -DCMAKE_C_COMPILER=clang \
      -DP3_P4RW_DECOMP=<Persona 4 decomp at the pin> -DP3_P4RW_IZANAGI=<Izanagi checkout> -DP3_RWCLEAN_IZANAGI=<Izanagi checkout at the rwclean pin>
ninja -C build p3pc          # at most 2 parallel compiles on a small machine: ninja -j2
P4PC_ISO=/path/to/disc.iso build/p3pc
```

Configuration takes a few minutes on a Windows-mounted checkout (the decomp is globbed). The first build compiles the whole mirror (~375 decomp units and
~150 platform sources). Build in a directory on the Linux file system, not under `/mnt/c`.

## The RenderWare inputs

The decompilation has no clean bodies for the RenderWare graphics library. Orpheus gets them from two read-only checkouts that are build inputs and are never
committed here (docs/p3/M2-REPORT.md says how the Persona 4 library is bound to Persona 3 through the twin map):

```sh
git -C <Persona4-Decompilation> archive 18016afe60c6c73bdc5d0c72177a29c6f25878c6 | tar -x -C ~/p4pin    # the pinned Persona 4 decompilation
cmake ... -DP3_P4RW_DECOMP=$HOME/p4pin -DP3_P4RW_IZANAGI=<Izanagi checkout>
```

- `P3_P4RW_DECOMP`: [Raikaru/Persona4-Decompilation](https://github.com/Raikaru/Persona4-Decompilation) at the commit above.
- `P3_P4RW_IZANAGI`: a checkout of [Raikaru/Izanagi](https://github.com/Raikaru/Izanagi) (its mirror tools, configuration, overrides and headers build the library;
  the build uses commit `eedf6b8f750dabc7435e74cb846d1788c84c8c37`).
- `P3_RWCLEAN_IZANAGI` (optional): an Izanagi checkout at the commit in `config/rwclean_pin.txt`, for the clean-room RenderWare layer (math and the
  `plcore` subsystems; [docs/p3/RWCLEAN.md](docs/p3/RWCLEAN.md)). `-DP3_RW_CLEAN=none` builds without it.

Without the first two the build links, but the RenderWare functions that Persona 3 has no body for stay logged traps and the game cannot draw.

## Options

- `-DP3_AUTO_INIT=zero|none|pattern` (default `zero`): every build zero-initialises the locals of the mirror and the game zero-fills its heaps (`P4PC_HEAP_ZERO`,
  on unless `=0`), so a read of memory the game never wrote sees zero on every target and the same routes play the same on Linux, win32 and win64
  ([docs/p3/bug-classes.md](docs/p3/bug-classes.md) classes 25 and 26). `none` builds the old mirror and `pattern` is the diagnostic flavour: an A/B for a
  bug hunt, not a supported way to play.
- `-DP4_RETAIL=/path/to/SLUS_216.21` additionally checks your executable against `config/retail_fnptr_words.txt` (SHA-256 `d1b163eb...`; only addresses are in
  that file).
- `-DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-win32.cmake` or `cmake/toolchain-win64.cmake`: the Windows builds.

## Regenerating inputs

All derived from the decompilation or the retail executable, none from game data beyond addresses:

```sh
python tools/p3/gen_config.py                                   # config/units.txt from the decomp's unit rule
python tools/gen_port.py fnptr-words --retail SLUS_216.21       # config/retail_fnptr_words.txt
```

## Maintainer tools

`tools/p3/remote`, `tools/p3/local`, `tools/p3/matrix.py` and `tools/p3/prepush.sh` build and run the port on remote hosts and compare targets. They are optional and
read their hosts and directories from the environment ([docs/p3/REMOTE.md](docs/p3/REMOTE.md) "Configuration"); nothing in them is needed to build or play.
