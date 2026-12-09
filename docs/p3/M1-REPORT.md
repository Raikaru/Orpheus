# Orpheus M1: a Persona 3 FES native build that links

**Result.** `cmake -G Ninja` + `ninja p3pc` produce `p3pc`, an i386 Linux executable (clang 19, `--target=i386-linux-gnu -m32`, 8.1 MB) from the Persona 3
FES decompilation's C and Izanagi's platform layer. It starts: it finds `SLUS_216.21` in the root of the P3 disc image (4,594,302,976 bytes), reads the
executable from it, maps the retail image at 0x100000, patches 2,620 function-pointer words, enters the retail entry point and stops at the first
function with no native body, as a logged trap (`TRAP sceSifInitRpc (PS2 0x005068a8)`). That is where M2 starts.

| | |
|---|---|
| Decomp units compiled | **400 of 403** (the 3 others are traps, listed below) |
| Retail functions with a native body (decomp C, override or port native) | 1,851 native symbols are referenced by the link |
| **Trap stubs** | **1,274** (61 are addressless names reviewed in `config/call_traps.txt`; the rest carry their retail address) |
| Function-pointer words patched | 2,620 = 2,307 native + 313 trap (of 14,808 code-valued words in the ELF, regenerated from it) |
| Overrides carried (identical-twin, address-translated) | **309** of 686 Izanagi overrides; **377 parked** |
| Inline asm | 587 statements shimmed; 213 marked functions with asm are traps or overrides |
| Vendor code (RenderWare, CRI, SCE, libc) | 2,367 byte-matched C functions compiled; 3,437 unverified drafts / raw `.word` asm blocks are **not** compiled (traps) |
| Parked Persona 4 layers | Golden mode, mods, battle simulator, settings pages, lockstep, test harnesses, P4 tests/tools/android/packaging |

Everything is committed to `main` of `github.com/Raikaru/Orpheus` (`decomp` is the `Megami-Decomps/p3fes-decomp` submodule at `acc384c`, gate 532).

## What each step of the task became

### 1. Game identity
`include/p4pc/game_profile.h` (+ `src/platform/config/game_profile.c`, and `tools/game_profile.py` for the build tools) is the one place the platform layer reads
the game's identity from: ELF name `SLUS_216.21` (and its SHA-1), title/region/serial strings, the three CVM containers in the kwln mount order
(`DATA`, `BGM`, `BTL`), save-directory prefixes (`BASLUS-21621Save`, `...SaveG`), and the executable's layout (gp `0x007D2CF0`, image `0x100000..0x9ACC80`,
BSS `0x7CDE80..`). It replaces the literals in `loader.c`, `p4iso.c`, `p4diag.c`, `vfs.c` (container table), `save_transaction.c`, `save_import.c`,
`import_card.c`, `android_main.c`. The loader is a new small `src/loader.c` (Izanagi's, with Golden/mods/battle-sim startup, is parked). Executable and targets are
`p3pc` / `p3decomp` / `p3port` / `p3portee`; the README and BUILDING.md describe the P3 port. The preference directory is `p3pc/Persona3FES`.

ISO identity: `tools/p3/check_iso.py <iso>` is the offline form of the loader's check and was run on the supplied disc: root = `BTL.CVM`, `BGM.CVM`, `DATA.CVM`
(each `CVMH`), `SLUS_216.21` (9,096,860 bytes, SHA-1 `3929cd7c...` = the retail executable), `SYSTEM.CNF`, `LIB31/`. The same disc through `p3pc` passes
`p4diag: disc: ... Persona 3 FES USA (SLUS-21621) check passed`. (Izanagi's runtime check is "the ELF is in the root"; the SHA-1 is recorded for a stricter
check later.) No disc data is in the repository; `.gitignore` also excludes `SLUS_216.21`.

### 2. Decomp, mirror passes, units
`decomp/` is the P3 submodule (checked out LF). `config/units.txt` is the decomp's own unit rule (`srcunits.unit_sources()`: 403 units; 21 `#include`d unity parts are
pasted in by the mirror). Per-unit flags come from the decomp's `config/cflags.txt` (`tools/p3_mirror.py unit_flags_p3`; `-O4,p` -> `-O3`).
`tools/gen_port.py mirror` runs, in order: **P3 passes** (new, `tools/p3_mirror.py`): MWCC `#pragma push/pop` -> `#pragma pack(push/pop)`; `(*f)(...)` /
`(*f[])(...)` declarators; signed `mode(TI)`; `extern void X[]` -> `u8`; GNU89 header `inline` -> `static inline`; unity flattening; `#ifdef NON_MATCHING`
gate resolution (game units take the C draft, vendor units the INCLUDE_ASM branch); the game's `main` renamed `p3_retail_main`; **inline-asm shim** (every asm
statement and `syscall(n)` becomes `P3_ASM_UNSUPPORTED()` = `__builtin_trap()`, `sqrt.s` becomes `p4pc_ee_sqrt`, a marked function containing one, or
calling a macro that expands to one, is cut to a prototype so its address is a logged trap or an override's); **vendor strip** (see policy). Then Izanagi's
generic passes unchanged (prototype joining/reconciliation/hoisting, retail-data externs, narrow/float/quad return fixes, argument-class reordering, implicit
callee declarations, offset assertions, port-owned storage). Izanagi's P4-address passes (`pass_taskwork_argument`, `task_create_returns`, `apply_passthrough_calls`,
`pass_effect_kind_dispatch`, `widen_narrow_returns`, `pass_soft_double_types`, `verify_override_argument_order`, `remove_inactive_movie`, `drop_duplicate_promoted_definitions`,
the mod/Golden codegen) are not run; P3's decomp is typed (`kwlnTaskGetWorkData(task)`) where P4's needed them.
`apply_mirror_fixes` has a second, late list (`config/mirror_fixes_late.txt`, 14 rows: spellings the prototype passes produce and decomp arity/declaration
defects; each has its reason). The reviewed-hunk fence (`config/mirror_contracts.json`) is switched off (`P3_MIRROR_CONTRACTS=1` turns it on): it fingerprints
P4's pin and its line diffs of 400 units cost minutes; it needs a P3 baseline.

Compile result: **400/403 units.** **Excluded (their functions become named traps):** `y_misc.c`, `y_stparts.c` (struct-by-value arguments `YVec3f`->`const RwV3d *`, undeclared
`sFusionPanelSpinAxis`: the prototype/arity defects port0 is fixing) and `re4/sfx_zmv_forward_bbd8.c` (a float passed where the callee takes a pointer). The ee-gcc vendor units (`libadxe`, `re4`) now get
their own `-I` roots *before* the default `include/` (their `cri_adxf.h` is not the game's), as in the matching build, which brought the six `libadxe` units that first failed on `ADXSTM`/`ADX_FS` back in.
Retail-named libc/libm entries the decomp calls but P3 compiles no body for (`fstat kill qsort abs acos acosf asinf atan2f fabs`, malloc family: no identical twin of P4's
`malloc`/`strtok`/`vprintf`) are renames in `include/p4pc/libc_rename.h` that bind to traps for now.

### 3. Address tables
- `config/retail_fnptr_words.txt` regenerated from the retail ELF (`gen_port.py fnptr-words`, P3 ranges: code `0x100000-0x5A2000`+`0x77F710-0x781000`, data
  `0x5A2000-0x77F710`+`0x781000-0x7CDE80`): 14,808 words, ELF SHA-256 `d1b163eb...`. Only addresses are stored.
- Trap generation: the tables step now also places every vendor function by the **name the decomp gives it** (the `INCLUDE_ASM("path", NAME)` / definition next to
  each `// FUN_` marker, in every decomp source, plus `#pragma alias` and `symbol_aliases.txt`), so a function with no body is a trap under its real name and address.
- `config/port_symbols.txt` (71 rows): 46 P3 addresses reached from P4 names through the twin map (`HAnimClose`, `PL2LINK_*`, `RwRaster*`, `ahxsbf_mult_win*`, the TIMER0 handler...) and 25 translated from Izanagi's own
  `port_symbols.txt`/`_manual.txt` (RW free-list sizes, module records, plugin registries, `_rpGeometryNativeWrite`...: 25 of the 29 rows with a trusted twin).
  `config/native_names.txt` (21) and `unbound_natives.txt` (3) are the twin translations that survive validation (73 of 95 rows name functions P3 does not compile:
  `docs/p3/config-dropped.txt`). `config/port_owned.txt` (16): CRI storage the decomp declares `extern` and nothing defines (`sjmem_obj`, `adxpd_obj`, ...), plus 5 defined in
  `src/cri/p3_cri_storage.c`. `config/call_traps.txt` (61): the reviewed addressless set, regenerated for P3.
- Platform layer: all Izanagi port code was retargeted by `tools/p3/retarget.py`: `func_/FUN_/D_/DAT_/iGp...` names with an **injective** identical twin are rewritten to the P3 address
  (858 function tokens, 24 data, 12 gp); a name with no (or an ambiguous: 96 P3 functions are claimed by 251 P4 stubs) twin becomes `p4only_<name>` so it can no longer alias an unrelated
  P3 function (260 tokens, 53 files: the M2 list below). Retail-address literals were retargeted where the address is a unique identical function start or twin-referenced data:
  1,620 sites; 904 sites remain (`docs/p3/unmapped-literals.tsv`). 80 port natives that duplicated Persona 3's matched C were renamed `p3dup_*` (`docs/p3/native-duplicates.md`).

### 4. Overrides and vendor code
`tools/p3/carry_overrides.py` carries an Izanagi override when its P3 twin is byte-identical (address-masked), the P3 target is claimed by no other P4 function, it is not a
product hook, the retargeted text names no P4-only address, and the P3 marker is in a compiled unit; `tools/p3/park_failing.py` moves the carried ones that then fail to compile.
**309 carried** (RenderWare transliterations, VU0 math, CRI leaf code), **377 parked**, all in `docs/p3/override-worklist.md` with the reason: 211 have no identical P3 twin (93 none, 109 near/edited,
9 weak/ambiguous), 94 were carried and then failed against P3 (`docs/p3/override-failed.tsv`: P4-named helpers, undeclared P4 data names such as `fGpffff815c`, signature differences),
52 name P4 functions with no twin (`p4only_`), 13 are product hooks, 4 share a twin with other P4 functions, 3 carry unmapped literals. Literal retargeting maps the global pointer
(`0x007690F0` -> `0x007D2CF0`) and the RenderWare engine block (`0x008872E0..` -> `0x00960070..`) in addition to the twin map. The 26 `overrides/static/*` helpers and `CLAIMS.md` are parked with the P4 set.

Vendor policy (the stated one, made concrete): P3's vendor units hold byte-matched C next to Ghidra-style drafts. **Only byte-matched C is compiled** (`tools/p3/data/function_state.tsv` from the
decomp's progress census); every other vendor function is a trap, an override, or (not done yet) a P4 stand-in. The P4-decomp C stand-ins for identical twins and
`src/rwclean` were **not** wired in M1: with the verified P3 C plus 309 overrides the build links, and the stand-ins are the first M2 lever for the 338 RenderWare and 353 CRI
trapped drafts (below). `src/rwclean/` is kept but its `rw_clean.json` subsystem list is empty (its units are P4 paths).

Trap census (1,274): CRI unverified drafts 359, RenderWare unverified drafts 338, game functions 213 (matched C that is stripped for VU0/hardware asm or lives in an excluded unit), RenderWare asm-only 132,
CRI asm-only 103, addressless 61, SCE guarded drafts 40, libc 4, other 24.

### 5. Parked Persona 4 subsystems
Moved (not deleted) to `parked/p4/`: Golden mode (`src/platform/golden`, renderer glue), the mod host and its game tables/stages (`src/platform/mods`, `models`, mod-save transport/sidecars,
Luau tooling), the battle simulator (Zig, `battle_sim`), settings pages, lockstep, the P4 harnesses and drivers (battle/menu/newgame/title), the P4 tests (1,083 files), examples, `mods/`,
Android/packaging/zig build files, Izanagi's `config/` and the 689 P4 overrides, and Izanagi's CMake fragments (`parked/p4/cmake/sources`) and loader. The few calls they leave in kept code (renderer, movie
player, pad) are answered by `src/platform/p3_parked_layers.c` (inactive-layer stubs that keep each header's prototype). The ps2 memcard keeps Izanagi's transactional save code; the mod
sidecar transport is a do-nothing header. The P4 save importer is built but untested against P3 saves.

## Policies and deviations to know about
- **NON_MATCHING:** game units compile the decomp's C drafts (3 functions: `_h_camp_comu.c 001355c0`, `sfl_ground.c 00239170`, `y_stparts.c 00447f90` is in an excluded unit); vendor units do not.
- **Guards off:** `crt_guard`/`no_fma`/UB/fall-off guards and the 64-bit (`port64`), Windows, macOS and Android targets are not wired; only Linux i386 exists. `P4_EE_FLOAT` (EE add/div/sqrt IR rewrite) is on.
- **Retail bytes:** none in the repo; the ELF is a runtime input and `-DP4_RETAIL` an optional check.
- Several `config/` files keep their Izanagi names (`p4pc.ini`, `P4PC_*` variables, `p4_`/`P4_` identifiers): cosmetic, as the inventory recommended.
- The build is slow to *configure* on a Windows-mounted checkout (~2.5 min, repo globs); build in the Linux file system.

## Next blockers for M2 (boot to first frame)
1. **SDK/IOP natives are unbound.** The first trap is `sceSifInitRpc`; then `sceSifInitIopHeap`, `sceSifRebootIop`, `sceSifLoadModule`, `sceSifCallRpc`, `sceCdDiskReady`, `scePadInit`,
   `sceMc2Init`, `sceDbcInit`... Izanagi binds these by P4 address (`kwlnInitIop` is a *near* twin, `kwlnInitPS2Systems`, not carried). 260 `p4only_*` tokens in 53 files
   (`kernel_thread.c` 14, `ps2_kernel.c` 10, `files/*` 27, CRI glue ~130) are natives of P4 functions with no identical P3 twin: each needs a P3 address (by name from `symbol_addrs`/`name_sources`,
   by hand, or by a near-twin review) and `config/native_names.txt` rows.
2. **904 unmapped P4 address literals** and the TIMER0/boot constants (`kernel_init.c` COUNT delta, `RpRandomSeed`, the exit-glue struct, the field-parity handler) must be re-measured on P3; `crt.c` calls
   `func_0050d658` (the SDK C-runtime init) as a trap, and the exit glue does not model the atexit list.
3. **Libc/heap:** `malloc`/`strtok`/`vprintf` have no identical P3 twin and `fstat kill qsort abs acos... fabs` are traps; the literal retail EE newlib heap (`ee_heap.c`) must be bound to P3's
   addresses before the kwln boot heap works.
4. **RenderWare/CRI traps:** 338+353 unverified vendor drafts and 236 asm-only vendor functions. Wire the P4 decomp's C for identical twins (91% of P3's vendor functions have one) as vendor stand-ins
   and bind `src/rwclean`; the sky2 PS2 device/pipeline nodes are not compiled (P3's `p2core`/sky units are INCLUDE_ASM).
5. **VU0/MMI:** 213 marked functions are traps or overrides (118 in `mdlEffect.c`, plus `effMisc`, `btlFormation`, `btlUnit`). The 309 carried overrides cover part; the rest need the asm shim replaced by a real
   `$vf`/VU0-register translation (a mechanical lowering of the asm strings onto `include/p4pc/vu0.h`'s register file is feasible: the strings are straight-line).
6. **Excluded units** (3) and the 14 late-fix rows go away as port0's prototype/arity fixes arrive by submodule bump; re-enable `P3_MIRROR_CONTRACTS` afterwards.
7. **Disc layer:** the CVM reader assumes P4's `CVMH` header (present on all three P3 CVMs); path form `CDV:data.cvm` (no slash) and the ROFS/ADXF containers (`ZZZZZ.BIN` is gone) need checking against P3's mount list at `0x578818`.
8. **Saves:** P3's `BASLUS-21621Save%d` and the `SaveG` kind need save-format work; the P4 importer assumptions are unverified.

## Reproduce
```sh
git clone --recurse-submodules https://github.com/Raikaru/Orpheus.git && cd Orpheus
cmake -S . -B ~/build -G Ninja -DCMAKE_C_COMPILER=clang && ninja -C ~/build -j2 p3pc
P4PC_ISO=/path/to/disc.iso P4PC_TRAP_CONTINUE=1 ~/build/p3pc   # log: ~/.local/share/p3pc/Persona3FES/p4pc.log
```
Regenerate: `python tools/p3/gen_config.py`, `python tools/gen_port.py fnptr-words --retail SLUS_216.21`, `python tools/p3/carry_overrides.py --write`.
Analysis inputs (addresses only): `tools/p3/data/{twinmap,override_map,addrmap,function_state}.tsv` (from `<izanagi-spike>` spikes B and C).
