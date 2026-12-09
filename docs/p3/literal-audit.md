# Retail-address literals in the port code (audit/literals)

Izanagi's port code names retail data and functions by absolute guest address. Persona 3 is another executable, so a Persona 4 address that survives in
`src/`, `include/` or `overrides/` reads or writes whatever Persona 3 keeps there, without a word in any log. M1 retargeted the literals that a map covered
and listed 904 sites it did not (`unmapped-literals.tsv`, now removed); M2 found one of them by hand (`ADXM_Setup` writing Persona 4's counters into Persona 3
data). This audit read **every** in-range literal and left none unreviewed.

## The rule and the check

`tools/p3/check_literals.py` (run by the build: `p3_check_literals`, option `P3_CHECK_LITERALS`) scans code (comments and string bodies are skipped) for hex
literals in `0x00100000..0x009ACC80` and fails on any that is not one of

| class | meaning |
|---|---|
| `p3` row of `config/p3_literals.tsv` | the Persona 3 address, with the evidence (`own:<fn>` the Persona 3 function the code implements forms it; `twin:<p4 addr>` the unique-claim identical twin maps the Persona 4 address it replaced to it; `content:`/`string:<p4 addr>` the bytes at both addresses are equal; `fn:`, `asm:<fn>`, `symbol:<name>` (the decomp's own name), `gp:`, `manual:<reason>`) |
| `const` row | not an address (a mask, a size, the lowest guest RAM address) |
| `port-owned` row, or `P3_PORT_KEY(a)` | a Persona 4 number the port uses as the key of its own host table (the libm coefficient tables of `ee_dlibm.c`/`ee_libm.c`) |
| `P3_NO_COUNTERPART(a4)` | Persona 4 data with no Persona 3 counterpart, **a logged failure**: the first use of each site logs a `TRAP` line and stops the run (`P4PC_TRAP_CONTINUE=1` goes on), and the value is the address of a zeroed port-owned block, so nothing reaches Persona 3 memory |
| `P3_NO_COUNTERPART_SOFT(a4)` | the same for diagnostics and capture tooling (state dump, walk scripts, the diag area): one log line per site, no stop |
| `P3_NO_MATCH(a4)` | a Persona 4 address used only as a compare key (the widescreen layout rules of `p4gl_im2d.c` match Persona 4 draw callbacks and queues): never matches in Persona 3, logged once |
| `pending` row | a known wrong address whose fix waits on an uncommitted change elsewhere; fails under `--strict` |
| generated override | `overrides/*.c` that `tools/p3/mips2c_ee.py` wrote from the Persona 3 executable carry only Persona 3 addresses by construction |

`tools/p3/audit_literals.py verify --p3-elf SLUS_216.21 [--p4-elf SLUS_217.82]` re-checks the evidence of every `p3` row against the executables (824 of 824
checkable rows hold; the other 21 are `symbol:`/`gp:`/`manual:`), and `propose` lists the literals the ledger does not know with the evidence that holds. The
executables are inputs; nothing of them is stored.

## What the audit found (all fixed in this branch)

- **Seven carried overrides used `P3 gp - P4 displacement`** (`0048cfa0`, `0049aaf0`, `0049b2e0`, `004d1a50`, `004d2b50`, `004d2ed0`, `004d3300`): the retarget
  mapped the global pointer and kept Persona 4's distance below it, so they read and wrote other globals than their Persona 3 twins (Persona 3 uses
  gp-0x4F48 where the override had gp-21552, and so on). Each displacement is now the Persona 3 function's own (tier-A twin votes and the function's own
  gp-relative accesses agree).
- `overrides/004f4950.c` added Persona 4's engine block + 0x38 (`0x887318`; a literal without the leading `00`, so no pass saw it); it is `0x009600A8`.
- **`ee_dlibm.c`: 102 sites `0x00750000` had been rewritten to `0x007C0000`**; `dlibm_constant(t7 + off)` indexes the file's own host table by the Persona 4
  key, so the index was 57,344 entries beyond a 348-entry table. Restored; the key is `port-owned`.
- CRI natives: `adxt_start.c`/`ahx.c` kept the ADX key table's use count at `0x007B2E10` (Persona 3 keeps the ADXT copy at `0x007838CC`, the AHX copy at
  `0x007973A0`; `0x007B2E10` is a third copy's); `ahx.c func_005519e8` **wrote 1,025 and 4,097 bytes at Persona 4's `0x0072a880`/`0x00728960`** (Persona 3's tables
  already sit on a 32-byte boundary, so the copy is onto itself); `func_0054de00/de18` used `0x007286f4/f8` (the AHX error callback is `0x007973A4/A8`); and 90
  more P4 data addresses and strings in `ahx.c`, `aixp.c`, `ci_dv.c`, `ci_ht.c`, `acssnd.c`, `adx_init.c`, `adxt_svr.c`, `acs_step.c` are retargeted by evidence
  (twin votes with equal bytes at both addresses, or the same string).
- `ee_decimal.h`/`ee_dtoa.c`/`ee_scanf.c` (printf/strtod) read Persona 4's powers-of-ten tables, `"Infinity"`/`"NaN"` and the newlib reent pointer at Persona 4
  addresses; `sfmpvp.c` kept the libmpeg error record at `0x00948978`; `ps2_pad.c`/`ps2_kernel.c` read Persona 4's frame counter `0x00764290` (Persona 3: `gFrameCount`
  `0x007CE108`, named by the decomp).
- Persona 4 game-state readers (`capture_state.c`, `state_dump.c`, `p4diag.c`, `walk_script.c`, `pad_sdl.c` trace) are `P3_NO_COUNTERPART_SOFT` except the five whose Persona 3
  name the decomp gives (`gMtScene`, `gDungeonTask`, `gBtlEnemyDataTable`, `sFilterCurrent`, `gFrameCount`).
- 181 headers of Persona 4's lockstep, mod, golden, battle and game-table layers that no Persona 3 object includes moved to `parked/p4/include/p4pc/` (with
  `src/viewer/p4pc_viewer.c`); the live headers keep their literals reviewed.
- `datamap2.tsv`/`addrmap.tsv`: 40 data rows that collapse several Persona 4 addresses onto one Persona 3 address (the shape-identical 24/32-byte wrappers: five ADX
  key counters onto `0x007B2E10`, six RenderWare module getters onto `0x007CE7F4`, ...) are marked conflicting (they are not used by the retargeters or the
  RenderWare library binding any more); the two that Persona 3's asm settles (`0x00714c1c -> 0x007838CC`, `0x007286f0 -> 0x007973A0`) are corrected.
