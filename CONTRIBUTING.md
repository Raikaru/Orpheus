# Contributing to Orpheus

Thank you for looking. Orpheus is an early-stage native port of Persona 3 FES; bug reports with a log, build fixes and documentation corrections are the most
useful contributions today. Please open an issue before starting anything large.

## Ground rules

- **No game data, ever.** Do not commit, attach or paste disc images, the game's executable, extracted assets, saves, memory-card files, screenshots of game
  content or RAM dumps. The build reads no retail input beyond addresses (`config/retail_fnptr_words.txt`); keep it that way. `.gitignore` excludes the usual files.
- **The decompilation is not edited from here.** Fixes that are right for both builds go to [p3fes-decomp](https://github.com/Megami-Decomps/p3fes-decomp)
  through its own contribution rules. Orpheus carries its adjustments as mirror rows (`config/mirror_fixes*.txt`) and port code, never as `#ifdef`s in the decomp.
- **Data stays at its retail address.** When retail code reaches a symbol at a fixed address, the port places it there (`config/port_symbols.txt`, with the
  evidence); only statics that retail never references are port-owned (`config/port_owned.txt`).
- **Replace at the game's own seam**: the wrapper layers (CVM and file access, pad, memory card), the RenderWare device and pipeline nodes for graphics. Use raw
  SCE calls only when there is no seam. GS, DMA, VIF and VU1 code is never transliterated; it is replaced at the pipeline-node seam.
- **Asm callees are in scope.** When you translate a function, translate its asm-only callees too: a function is done when its callees are native, not trap stubs.
  Start from the generated draft (`tools/mips2c.py`, specs in `tools/mips2c/`) and check the result against the asm.
- **One definition per retail address.** `overrides/<addr>.c` defines the retail-named function first, with external linkage, after a `// FUN_<addr>` marker; helpers
  follow it or go in a header. The table step fails when a marker binds anything else.
- **"It builds" is not "it works".** Run the path you changed (a route from `tools/p3/routes`, or a test under `tools/p3/tests`) and quote the output. If you
  produce an image, look at it.
- **Scripted input only for automation.** Anything unattended (CI, route runs, soak tests) must use `P4PC_INPUT=script` so it never reads a physical pad or keyboard.
- **Determinism matters.** Two runs of the same route must produce the same game state. Do not add behaviour that depends on stale memory, the host clock or
  thread timing; see `docs/p3/bug-classes.md`, the list of classes of defect this port has met.

## Building and checking

[BUILDING.md](BUILDING.md) has the build. The build itself runs the guards (`check_abi`, `check_translation_arity`, `audit_bounds`, the address-literal check and the
64-bit census) and fails on a new finding; their ledgers are the files under `config/` that end in `_ledger.tsv`. A change that moves a ledger row says why in the row.

To compare targets, `tools/p3/matrix.py` builds and runs a set of scripted routes on Linux, win32 and win64 and compares the game state and the audio
checksums; `tools/p3/prepush.sh` is its short form. Both use the optional remote tools described in [docs/p3/REMOTE.md](docs/p3/REMOTE.md) and need hosts of your own;
without them, build and run a route locally and say what you ran.

`python tools/check_doc_links.py` checks the local links of the Markdown files.

## Pull requests

- Keep a change to one subject; describe what you ran and what you saw.
- Match the style of the file you touch. Comments say why, not what.
- By submitting a change you agree that it is licensed under the project's MIT licence ([LICENSE](LICENSE)). Code derived from the retail game's own code (reconstructions) is not licensed by this project; keep such code in `overrides/` or `src/cri/`, or, when Izanagi has the same code, in the shared `engine/` (listed in its `NOTICE`) as the existing files do, and do not copy text from vendor SDKs, other decompilation projects or tools whose licence does not allow it.

## Reporting bugs

Attach the log (`p4pc.log` in the data folder, [docs/platform/diagnostics.md](docs/platform/diagnostics.md)), the platform and GPU, and what you were doing. Do not attach saves or screenshots that show game content.
