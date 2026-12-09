# Orpheus documentation

The documents of the Persona 3 port. (The platform layer's own pages, inherited from Izanagi, are in [../platform.md](../platform.md).)

| Document | What it is |
|---|---|
| [M1-REPORT.md](M1-REPORT.md), [M2-REPORT.md](M2-REPORT.md), [M3-REPORT.md](M3-REPORT.md) | the milestone reports: the build that links, boot to the first frame, and the route from the title menu through the story (with the trap-by-trap tables and the open items) |
| [bug-classes.md](bug-classes.md) | the recurring classes of defect the port met, the checkers that find them and what they found |
| [RWCLEAN.md](RWCLEAN.md), [RT2D-PLAN.md](RT2D-PLAN.md), [../rw_clean.md](../rw_clean.md) | the clean-room RenderWare math layer from Izanagi and its binding to Persona 3; the Rt2d plan |
| [AUDIO-NATIVE.md](AUDIO-NATIVE.md), [../audio.md](../audio.md) | CRI ADX and the sound path |
| [WINDOWS.md](WINDOWS.md) | the Windows builds (i386 and the 64-bit guest-memory model) |
| [INPUT-SCRIPTS.md](INPUT-SCRIPTS.md) | scripted, state-keyed input (`P4PC_INPUT_SCRIPT`) and the routes in `tools/p3/routes` |
| [SAVE-IMPORT.md](SAVE-IMPORT.md) | importing PlayStation 2 saves as memory-card fixtures |
| [ORACLE.md](ORACLE.md) | comparing the port with the retail game at checkpoints (needs a PCSX2 hook that is not part of this repository) |
| [OVERHEAD.md](OVERHEAD.md), [OVERHEAD-PLAN.md](OVERHEAD-PLAN.md) | measuring the port's overhead and its frame-rate drops |
| [REMOTE.md](REMOTE.md), [LOCAL-RUN.md](LOCAL-RUN.md) | the optional maintainer tools that build and run the port on remote hosts or on a local Windows machine |
| [override-worklist.md](override-worklist.md), [twin-audit.md](twin-audit.md), [literal-audit.md](literal-audit.md), [native-duplicates.md](native-duplicates.md) and the `*.tsv` / `config-dropped.txt` files | generated audits of the overrides, the twin map, the retail-address literals and the natives |

## Placeholders

The documents of this directory were written for a working setup that is not part of the repository. Where they name a directory or host, the name is a placeholder:
`<work>` and its subdirectories (`<remote>`, `<local>`, `<shots>`, `<saves>`, `<evidence>`, `<ccache>`, `<audio-work>`) are the maintainer's local work area (`ORPHEUS_WORK`), `<build-host>`,
`<shared-host>` and `<picture-host>` are ssh aliases of remote hosts, `<izanagi>`, `<p4-decomp>` and `<izanagi-rwclean>` are local checkouts of Izanagi and the Persona 4 decompilation,
and `<evidence>` holds run records that are not published; a figure that cites a file there is a measurement of that run, not something you can open. [REMOTE.md](REMOTE.md#configuration) has the table.
"An earlier batch" stands for work done in an earlier session of the project; `<hook>` and `<disc>` are the PCSX2 hook and your disc image.
