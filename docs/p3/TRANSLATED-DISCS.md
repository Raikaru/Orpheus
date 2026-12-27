# Translated and patched discs

Orpheus runs its own compiled copy of the game's program. From the disc's boot program (`SLUS_216.21`) it uses the
**data**: the whole ELF is loaded into guest memory, so texts and tables a patch edits there arrive by themselves. The
**instructions** a patch changes never run. `src/platform/files/program_variant.c` handles what follows from that; with
the US disc it does nothing and prints nothing.

| what a patch does | what Orpheus does |
|---|---|
| appends a segment above the game's memory | the heap starts after the last loaded segment (`src/crt.c`) |
| moves a message file the program carries (rewrites the `lui`/`addiu` that forms its address) | reads the two instructions; follows them when they keep their shape and the target is a message file with every record the game asks for |
| moves and extends the calendar's table of event names | the same, with the loop's count |
| changes anything else in the program | logged: `p3pc: program: ... differs from the US release ... in N of M functions` with their addresses |
| leaves a message record with no data | the prompt is skipped and answered No; one log line |

A player's `orpheus.log` therefore shows a changed program in its first lines. The player is only told on screen when
something of the game would be missing (a message file Orpheus cannot find).

## Known translations (compared instruction by instruction, 2026-12)

| patch | functions changed | data the instructions move | not applied |
|---|---|---|---|
| Spanish, TraduSquare / Traducciones del Tío Víctor v1.1b (NTSC-U) | 96 | camp messages `005d7ae0` -> `005e2b30`; event names `0083aaa0` (35) -> `007c8530` (70); a 12 KB segment at `009acc80` (movie file list and other texts) | the translation's own code: movie subtitles, wider layouts, Spanish word order in a few lines |
| Portuguese (BR), Phantasie Translate (also released by João13 / crisdebug: the same patch file) | 3 | camp messages -> `006889d0`, battle revival message -> `00688de0`, name entry messages -> `00688d10` | nothing |

To check another one: apply it to a copy of your own disc image, extract `SLUS_216.21`, and run
`tools/p3/tests/program_variant.sh <your US SLUS_216.21> <the patched one>`: the last block prints what Orpheus makes of it.

`src/platform/files/program_retail.inc` (function starts and CRC-32s of the US program, no program bytes) is written by
`tools/p3/program_retail.py` from your own `SLUS_216.21`.
