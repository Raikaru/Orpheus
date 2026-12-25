# The shared engine (`engine/`)

`engine/` is a submodule: [PersonaPS2-engine](https://github.com/Raikaru/PersonaPS2-engine), the platform code that Orpheus and Izanagi both use. Its
README explains the layout, the address symbols and the rules for what may go in. This page is about how Orpheus uses it.

A clone needs both submodules: `git submodule update --init`.

## Where a file is

An engine file keeps the path it had here, under `engine/`: `src/platform/ps2_kernel.c` is `engine/src/platform/ps2_kernel.c`. Includes did not change
(`#include "p4pc/guest.h"`), because `engine/include` is on the include path after `include`.

Engine sources name retail functions by symbol. `engine/games/p3fes/ps2e/game_addrs.h` gives each one its Persona 3 address, so `EN_dpadd` compiles as
`func_00531170` and the rest of the build links against it as before.

## Tools that read sources as text

`tools/engine.py` lists the source and include directories and reads a file with the symbols replaced. A tool that looks for `func_<address>` in the
port's sources must use it (`engine.source_roots`, `engine.include_roots`, `engine.read`); otherwise it misses the engine's natives without an error.
`tools/gen_port.py`, `tools/p3/check_literals.py` and the seam and prototype audits do.

## Changing engine code

1. Commit the change in `engine/`, and add new address symbols to every game's header.
2. Run `sh tests/run.sh` there.
3. Commit the new submodule revision here, and rows in `config/p3_literals.tsv` for new addresses (paths start with `engine/`).

A change that only one game wants belongs in that game: move the file back out of the engine, or split it.
