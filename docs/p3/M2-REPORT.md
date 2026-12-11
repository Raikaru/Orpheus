# Orpheus M2: boot to the first frame (work in progress)

**State.** `p3pc` builds (Linux i386, clang 19, in the Linux file system) and **runs from the retail entry through the game's start-up, the memory-card prompt, the CRI logos, the opening movie
and the attract sequence to the title screen and its menu** (`<shots>/`, 30 fps, no crash, no trap in the path):

| frame | file | what |
|---|---|---|
| 20 | `first-frame-memcard-check-fixed.png` | blue background, **"Checking memory card (8MB) (for PlayStation®2)..."** in the game's own font (`first-frame-memcard-check.png` is the same frame with noise for glyphs: row 33) |
| 100 | `memcard-prompt-no-card.png` | "No memory card (for PS2) inserted in MEMORY CARD slot 1 ... Start the game anyway? Yes / No" |
| 400 | `cri-logos-after-memcard-prompt.png` | the Sofdec and ADX logos (after Yes) |
| 900, 2000 | `opening-movie-1.png`, `opening-movie-2.png` | the opening movie, decoded by the port's SFD demuxer and libavcodec (`mwply.c`) |
| 1250 | `p3f_1250.png` | the title ("PRESS ANY BUTTON", P3F PERSONA3 FES) |
| 1500 | `title-screen.png`, `title-menu-the-journey.png` | the title menu (The Journey / The Answer; LOAD GAME / NEW GAME / CONFIG), the Atlus logo (`atlus-logo.png`) when it idles |

A from-scratch build of the committed tree (`git archive` of d0c9d60 plus the decomp at 8bbffd9, `cmake -G Ninja` + `ninja -j2 p3pc` in a new directory: 659 steps, exit 0) boots to the same title
(`clean-build-title.png`).

Inputs are scripted: `P4PC_AUTOPRESS_FRAMES=1 P4PC_AUTOPRESS="left@150:6,cross@220:6,start@1000:6,start@1300:6,cross@1540:6"` (times are frame flips), captures
`P4PC_CAPTURE_FRAMES=20,100,400 P4PC_CAPTURE_PNG=shot_%d.png` (presented frames). The next step is the New Game path (Blockers 2).

| | M1 (6581c1e) | M2 part 1 (9e10540) | M2 part 2 (752bec2) | part 3 (533d55a) | now (85b2e44) |
|---|---|---|---|---|---|
| Trap stubs (link) | 1,274 | 1,167 | 865 | 916 | **893** |
| Function-pointer words patched | 2,620 | 2,627 | 2,626 | 3,048 | 3,048 |
| Translated retail functions (`overrides/` from `tools/mips2c/*.spec`) | 0 | 0 | 46 | about 125 | **149** (145 spec lines of the CRI/RenderWare specs) |
| Units compiled | 400/403 | 400 | 400 | 403/403 | 403/403 |
| First trap / stop | `sceSifInitRpc` | `_rwPluginRegistryAddPlugin` | `DTX_Create` (IOP DTX RPC) | `RwImageRead` of the font TMX (NULL image) in `H_Dbprt_Init` | **none on the path to the title menu** (traps logged and survived: `func_004b6500`, `func_004aa5c0`, `FUN_004f1780`, ACS/ADXT status functions) |

Run: `P4PC_ISO=<disc.iso> P4PC_TRAP_CONTINUE=1 build/p3pc` (log `~/.local/share/p3pc/Persona3FES/p4pc.log`); without `P4PC_TRAP_CONTINUE` the first trap aborts.
`P4PC_KT_TRACE=1` logs every guest thread switch.

## DTX/SJX: Izanagi never runs the IOP renderer (part 3)

P3 and P4 link the identical CRI build, and P4's retail run does call `DTX_Create` (the SIF trace in `docs/sif_rpc.md`: `dtx_create_rmt`, server 0x90000200, fno 2, twice). Izanagi never
reaches it: `adxi_rpc.c` says "the EE never reaches DTX through this client", because **Izanagi's ADXRNA wrappers are not the retail ones**. The retail wrappers are thunks to `PS2RNA_*`
(an IOP renderer behind SJX/DTX: `PS2RNA_Init` -> `SJRMT_Init`, `SJX_Init`, `DTX_Init`; `DTX_Create` -> `sceSifCallRpc`); the port's `ADXRNA_*` (the decomp's `re4/adx_rnaa.c`) call
`AXRNA_*`, which `src/platform/sound/axrna.c` defines over the host mixer (the PS2RNA report is modelled there). So no DTX server is answered and none was invented.

For P3 the same is done at the retail addresses: `overrides/005419c0.c` .. `00541cc8.c` (15 files, one per ADXRNA wrapper of the retail block 0x005419C0..0x00541CC8: Init, Finish,
Create, GetTime, GetNumData/Room, ExecServer, SetNumChan/Sfreq/OutVol/OutPan/OutBalance/BitPerSmpl, DiscardData, SetStmHdInfo) replace the `void f(void) { PS2RNA_x(); }` thunks with calls to
`AXRNA_*` (SetTransSw/SetPlaySw already tail-call the named `AXRNA_*`). The wrapper-to-function order was read from the retail block against P4's `libadxe/adx_rnap.c` and the anchors the twin map
has exactly; its `ADXRNA_SetBitPerSmpl`/`GetNumRoom` rows were in the wrong slot, so `config/port_symbols.txt` is corrected, `ADXRNA_Create/GetNumData/SetPlaySw/SetTransSw` got addresses and
`ADXRNA_SetTotalNumSmpl` is an empty function (`src/cri/adxrna_port.c`). `PS2RNA_Init`, `SJX_Init` and `PS2RNA_Create` are never reached; their translations are dropped (`tools/mips2c/skip.txt`).
`AXRNA_GetSfreq/GetOutVol/GetOutPan` were added to `axrna.c`.

## The port0 view list as a mirror pass, and the decomp at gate 534

`config/port0_views.tsv` is port0's list (117 rows: 113 owner-header includes, 3 by-value wrappers, the `fclDrawPackSprite` f32 call fix). `tools/p3_views.py: apply_port0_views` (run after the unity
flattening, before the prototype passes) does what each row says: includes the owner header (adding the prototype to the mirror's copy of the header when it lacks it), `#define`s a
placeholder callee (`itfMesMngSetFlagBits`) to the maintainer's name, drops the unit's local retail view (the K&R or block-scope declaration), generates the `_Generic` by-value wrappers from the two
prototypes (`K_FldFrame_AddMovePoint`, `K_FldFrame_AddTurnPoint`, `FldEvent_HasLineOfSight`: a struct value goes through a wrapper that passes the address of its own copy, a pointer passes through) and rewrites the
one call `fclDrawPackSprite(arg0, arg1, arg2, ids[index]);` to the six-argument call. On the gate-534 tree: 22 includes, 15 prototypes added to headers, 19 placeholder names aliased,
3 wrappers, 1 call fix, 18 local views dropped in 17 units; **`y_misc.c`, `y_stparts.c` and `sfx_zmv_forward_bbd8.c` compile** (`config/excluded_units.txt` is empty).

The decomp submodule is at **`8bbffd9` (gate 534)**. Ten rows of `config/mirror_fixes_late.txt` it made obsolete (the `mdlEffect` typedef spellings, the `nmSeqGetExtra`, `bpRes0021bb00` and
`FUN_004c21b0` arity rows, `evtMenuViewerTeardownNoop`) are dropped. (`SYNC_DECOMP=1 <work>/sync.sh` copies the submodule into the WSL tree, which `sync.sh` otherwise excludes.)

## Other mirror and tables passes of this phase

- `globalize_marker_statics` also reads the headers: CRI's own `libadxe/cri_cvfs.h` declares `getDevice`, `toUpperStr` and `getDefDev` `static`, which made their retail addresses traps.
- `LAB_<addr>` names (Ghidra code labels the decomp defines as tentative arrays) are retail data (`DATA_NAME_RE`), not host storage (three units defined them and failed to link).
- `forward_thunk_arguments` (`tools/p3_views.py`): `void thunk(void) { callee(); }` takes and forwards a typed callee's parameters.
- **Retail data that the decomp defines as C globals and the translated code reaches by address is one object now** (`tools/p3_placed.py`, `config/port_symbols_manual.txt`): the SVM state of `re4/svm.c`
  (14 words and tables at 0x007B262C..0x0099A0C8; the `svm_svr_ftbl` slots are 12 bytes in retail and 8 in the decomp: a `config/mirror_fixes.txt` row adds the third word) and the CVFS device table
  (`cvfs_tbl` 0x00997658, `cvfs_defdev` 0x00997858). Before, translated `SVM_SetCbSvr` wrote one table and translated `SVM_ExecSvrFunc` read another.
- `config/retail_fnptr_starts.txt` (`tools/p3/fnptr_starts.py`, addresses only, from the retail executable): function starts that retail vtables and callback tables point at and the decomp's
  symbols do not name (the mfCi/ROFS interface slots, 215 of them). A call through such a slot used to run MIPS bytes as x86 (SIGILL/SIGSEGV at a guest address); now each is a native or a logged trap.
- A translated function's call to a retail libc function that has a host name (`func_00524270` is `strcpy`, listed in `host_symbols_allow.txt`) is the host function.
- `tools/p3/retarget_literals2.py`: the literal pass of M1 only knew function starts and `twin-ref` data; `datamap2.tsv` (conflict-free rows) maps 89 more P4 data addresses in `src/cri` (strings, the AHX
  tables, ...). It is **not** run on `ee_dlibm.c`, `ee_decimal.h` or `src/platform/*`: constants collide with addresses there.

## The literal translator, phase 2 (`tools/p3/mips2c_ee.py`)

Bugs found by the run, each fixed in the tool (about 40 overrides were regenerated):
1. **A call's result read only by the next call's delay slot was dropped** (`jal strlen; jal memcpy; addiu a2, v0, 1`): `addDevice` copied about 10 MB over the guest. `ret_after` follows every path
   (`succs`) and counts reads by a following call and its delay slot.
2. **Function addresses formed by `lui`/`addiu`** (a callback given to `SVM_SetCbSvr`, a vtable slot) were guest numbers; on the i386 host a call through them executed MIPS bytes. The pair becomes the
   address of `func_<addr>` (`P4_FN_H2G(p3f_<addr>)`; the tables step makes it the native or a trap).
3. **Argument registers follow reaching definitions**, not the linear region before the call (the delay slot of a branch-likely ahead of a label was missed: `func_005353a0(blk, owner)` was called with one argument).
4. A conditional branch out of the function is a conditional tail call. A function that only passes its argument on has it listed by hand (`func 005576b0 args=i`): widening every pass-through
   parameter from the call sites' arities made 18 functions disagree with the decomp's typed callers, so it is not done.
5. Functions with no census row (tiny setters inside a larger symbol) are cut at their first `jr`.

## Trap by trap (continued)

| # | Trap / failure | Bound by |
|---|---|---|
| 11 | `DTX_Create` (above), `SJX_Init` | ADXRNA -> AXRNA at the retail wrappers |
| 12 | the CRI start-up traps `func_00537770/80/90`, `0054d220..0054d2e0`, `005353xx`, `00533xxx`, `00535xxx`, `005625xx`, `0054c9xx`... (about 60 functions) | `tools/mips2c/p3_cri.spec` (translated); `rounds2.sh` + `addspec.py`: a trap in the log becomes a spec line, regenerate, build, run |
| 13 | `cvFsAddDev` called a function pointer 0x2FF | `addDevice` result bug (translator 1), CVFS table placed |
| 14 | `0x0055E378`, `0x00559FC0`: mfCi/dvCi interface slots executed as x86 | `retail_fnptr_starts.txt` |
| 15 | ADXT server: `adxt_obj[0].stm == 1` | `ADXSTM_Create`'s inner result dropped (translator 1) |
| 16 | the ADXM server thread ran `ADXT_ExecServer`, then the ACS server step on a block with another layout | `func_005353a8` is a `near`, not identical, twin of P4's: it is translated (`jt` line for its switch) and the Izanagi native is dropped |
| 17 | `ADXT_ExecFsSvr` bound to the ROFS device removal (a hang in the ADXSTM bind loop) | the twin map's `ADXT_ExecFsSvr 0x0053B278` (an ambiguous 24-byte shape) is 0x0053E0B8 |
| 18 | `adxm.c` wrote P4 data (0x00922E20.., 0x007199B4 and the P4-only counters 0x00719A00/08/70/80) into P3 memory | mapped to 0x00997038.. / 0x00788664; the counters are removed |
| 19 | `rofs_host.c`'s volume interface table 0x00743BC8 | P3's is 0x007B2878 |
| 20 | `cvFsOpen` of `VOL:F11_001.TMX` failed: `ADXF partition open: ... not found` | the ROFS interface slots are tail-call thunks (the translator lost their arguments; now unprototyped tail calls), and `H_Cdvd_SelectDirectory` (overrides/00101520.c, Izanagi's override of its twin) remembers the selected directory, which the host VFS needs (`DATA/FONT/SIZE12/...`) |
| 21 | `H_Cdvd_ReadSync` spun forever polling `ADXF_GetStat` | the host handle's status poll (`p4pc_poll_devices`) was in a `p3dup_` native the decomp's C shadowed: `overrides/0053db90.c` calls it |
| 22 | `RwFexist` false: the default RenderWare device was never stored | `p4rw_manual.tsv` pairs the library's `D_00724840` with 0x007CE8BC |
| 23 | `RwImageRead` of the TMX returned NULL: the image's `fileSize` was 0 | see 24-28 |
| 24 | `H_Cdvd_Read` read the file size at `ADXF + 0x10` as 0 | **the translator dropped the fifth argument** of `func_005461c8` (ADXSTM bind-and-wait, `length` in `t0`: its `a1`/`a2` are the translated function's own parameters, so the heuristic that accepts `a4..a7` as arguments only with `a0..a3` all defined in the region refused it): the stream was bound with `nsct` = junk and the size sentinel (`0x7FFFF800` = `0xFFFFF` sectors) never replaced. Spec line `sig 005461c8 v iiiii` |
| 25 | `cvFsSeek`/`cvFsReqRd` ran the device slot with the offset and the sector count missing | functions that only pass arguments on (`jalr` with just `a0` set) have too few parameters: `func 00556478 args=iii`, `func 005564e0 args=iii` (`tools/p3/mips2c_ee.py` has no way to see a pass-through; **`<work>/arity_audit.py`** compares the translations' arity with the P4 twin's C where the P4 decomp has one: the two above were the only differences among the 28 it could check) |
| 26 | the ROFS slots (`0x0056c8c8..0x0056c9b8`) returned 0 / forwarded nothing | the census lumps neighbouring entries (24-byte thunks) into one row, so one override held three thunks and `p3c_00565d78()` was called **with no arguments and its result dropped** (tell returned 0). Function ends are cut at the next known start now (`config/retail_fnptr_starts.txt` + the census), each slot is its own function and a pure `j target` thunk is a jump (`p3t_<addr>`), `0056c960` is part of the seek (`end=0056c970`) |
| 27 | tail calls returned garbage (`ADXF_ReadNw`, `cvFsExecServer`, ACS server pass, 16 more) | **a `j target` out of a translated function discarded the callee's result** (`p3c_x(); return R[2];`): the call now returns the function's result class (`tail=True` in `call_stmt`). Changed 17 overrides |
| 28 | `H_Cdvd_ReadSync` spun forever on a stat that never reached 3 | the decomp attributes `0x0053d730` (**ADXF_ExecServer** over `adxf_obj`, stride 0x44) to `dtx.c`, a P4 twin of `DTX_ExecServer`, and loops over the port-owned `dtx_clnt` (host storage), so the per-handle step never ran: translated from the retail bytes (`func 0053d730`, `func 0053d640`) |
| 29 | the ADXM server threads never ran | the VBLANK callback `kwlnVblankHandler` (`ADXM_ExecVint`, then `sync; ei`) is inline asm in the decomp, so a trap: `overrides/00197fe0.c` (as Izanagi's `00100e30`) |
| 30 | the AFS partition load spun (`btlVoiceLoadAfs`: `sound/v490001.afs`) | the P4 natives of the partition load (`adxf_partition.c`) are bound to the P3 addresses (`0x0053c2f0` the inner `ADXF_GetPtStat`, `0x0053c2a0` its thunk) instead of the translation of the retail inner (which reads ADXF objects the host window handles are not); the ROFS window helpers are `p4pc_rofs_open_window/close_window` (they had the retail ADXF open/close names, `adxf_obj` slots were freed through the host heap), `p3dup_func_0053d3d8/0053dbc8` |
| 31 | `func_00541008` crashed in `RwFree` from the font code (a host race) | the ADXM vsync server entry called `p4only_func_004f1350/1380`, traps: they are the SVM lock hooks `func_005656c0` and `func_005656f0` (translated), so the server pass ran unlocked against the game thread |
| 32 | `lsc_ExecHndl`, `ldl/ldr/sdl/sdr` in `func_00563c28` (the SJ chunk split) | the translator knows the unaligned doubleword loads/stores now (`ee_ldl/ldr/sdl/sdr` in `include/p4pc/ee_game.h`); `gen_port` splices an override over a marker that is followed by the decomp's `Residual:` notes (`lsc_svr.c`) |
| 33 | the font glyphs were noise; every TMX texture was blank | `frFontRasterUploadGlyph` (the glyph raster loader) writes the 4-bit pixels in the GS's PSMT4 block order (the table at 0x006A28F0) into the locked raster, which on the PS2 is GS texture memory; the port's rasters are linear (`p4gl_raster.c`): `overrides/003b3f90.c` copies the linear glyph data. `tmxCopyViaScratchpad` (the bulk copy of the TMX loader: quadwords through the scratchpad with DMA 9/8, inline asm in the decomp) was a trap that copied nothing: `overrides/0010e630.c` is a memcpy |
| 34 | the memory-card message ran into the glyph decoder (`frFontCreateGlyphNode` got character 0x10, a negative glyph index, and `fmGslContDecodeRun` wrote past its 0x200-byte buffer: `RwFree` crashed intermittently, under CPU load) | the retail data word at the end of `inserted in MEMORY CARD slot` + ` 1.` NUL is `0x002E3120`, a function start: **the tables step patched 4 words of text as function pointers** (`config/retail_fnptr_words.txt` has 626 string-looking words; 595 of them are the tail of a longer text). `pointer_word_rows` drops the value of a word that follows four printable bytes. `P4PC_HEAP_CHECK=1` (the debug heap) found it at once (block size 548, the glyph buffer; `idx=-16` at the decoder) |
| 35 | the memory-card check never completed | `H_Memcard_PollCommand` calls `FUN_00514900()` (sceMc2CheckAsync) with its own first two arguments left in `a0/a1`; the decomp spells the call without them, so the native wrote its status through garbage pointers: `config/mirror_fixes_late.txt` row |
| 36 | `MOVIE START`, then black | the Sofdec player natives were traps: `overrides/0057c680.c` (mwPlyCalcWorkCprmSfd), `0057e378.c` (SetFrmSync), `0057e530.c` (GetCurFrm), `0057ee50.c` (RelCurFrm) forward to `src/movie/mwply.c` (create/destroy/status were bound by name already) and `overrides/001023f0.c` (`H_Cdvd_StartPlayback`: the whole path to `p4pc_movie_start`, as Izanagi's override of the twin). The opening movie plays |
| 37 | choosing The Journey crashed in `kwlnTaskGetAutoPriority` | `hmallocUpdateHonpenFileSetupTask` / `hmallocUpdateGojitudanFileSetupTask` call their step table entries `callbacks[step]()`; retail leaves the update task in `a0` and the steps take it as their parent task. The decomp spells the call without it, so on the host the parent was stack junk: `config/mirror_fixes_late.txt` rows (the same class as rows 24-27 and 35: **a decomp call without arguments that relies on the registers left by the caller**; each one is found when it crashes) |
| 38 | `func_004b6500` / `func_004aa5c0` (the movie task's Rt2d/RpWorld close) were traps | translated (`tools/mips2c/p3_rwext.spec`); they expose Blockers 2 |

## Blockers, in order (the list of part 3)

1. **Game functions with inline asm are traps** (213 marked functions: the decomp's `sync`/`ei`/DMAC/COP0 statements): the ones the boot reached are overrides (`kwlnVblankHandler`, `tmxCopyViaScratchpad`);
   each remaining one is found when its trap is logged. Textures that game code writes into locked rasters must be linear (row 33): other PSMT4/PSMT8 writers (`frFontRasterUploadGlyph` was the font's) will need the same.
2. **(Solved in M3, row 39 of docs/p3/M3-REPORT.md: four of the closers `func_004aa5c0` calls were traps, the re-open re-added live free lists to the ring.) New Game hangs in `RwFreeListPurgeAllFreeLists`** (`MT_Scene_Load`, `mt_scene.c:72`, 100% CPU): the library's ring of free lists (`_freeListList`, host storage; the free lists are the
   retail statics at 0x0095e7ec..0x0095fbd4, 36 bytes each, the `link` at +0x1c) is cyclic without passing the head. Found with gdb (`<work>/ga_cmds.txt` walks the ring): the ring is
   intact until the movie task: `H_SfdPlay_UpdateTask` calls `func_004b6500` + `func_004aa5c0` (the Rt2d/RpWorld **close**, now translated: `overrides/004b6500.c`, `overrides/004aa5c0.c`,
   which destroy 12 + 2 static free lists with `RwFreeListDestroy`) and `H_SfdPlay_DestroyTask` calls `func_004aa550` (the **open**, `func_004b1090` re-creates the two lists at `0x0095f9f0`
   and `0x0095fa20`). `RwFreeListDestroy` of the list at 0x0095f9f0 removed a link whose `next` was already garbage (`0x00d4889c`, a heap address): the static list struct was overwritten between
   its creation and the close (`rwLinkListRemoveLLLink` then wrote it into the neighbour), and the second `FreeListCreate` re-adds it to a ring that no longer reaches the head.
   Next: watch `*(int*)0x0095fa0c` from the first `FreeListCreate` (kwlnInitRenderer) to the close: who writes a heap pointer over the static free list `0x0095f9f0`
   (a retail data layout the port places differently: `D_0095ED94/98` are the pointers `FUN_004b1090` stores; `uGpffffaff0` etc. are gp-relative P3 words that `FreeListCreate` receives
   as `alignment`/`blocks`; a wrong gp-relative address would also explain a wrong `entrySize`). Expect more translated closers behind it (`func_004b11a0`, `004aa620`, `004adb50`, `004a91f0`, `004a53b0`,
   `004ac7f0` are called by `func_004aa5c0`; none trapped). The memory-card prompt says "No memory card" because `func_005136f8` fills P4's status words, not P3's `sMemcardInfo`
   (type 2, free clusters >= 0x4e): a card could be offered when those fields are known.
3. **The translator's pass-through blind spot** (rows 24-27): a translated function that only forwards its arguments (a `jalr` or a `jal` with `a0` defined and `a1..a3` left alone) has too few
   parameters, and a callee with more than four arguments whose fifth comes from `t0` is inferred as four. Each case found so far is a spec line (`args=`/`sig`); `arity_audit.py` finds the
   ones with a P4 C twin. The rest needs eyes on `jalr` sites of the CRI/ROFS wrappers (`cvFs*`).
4. **Natives bound by P4 address** (`p4only_*`, 260 tokens in M1): the ones the boot hit are bound (row 30, 31); the rest wait for the code that calls them.
5. **Unmapped P4 literals in the CRI natives** are listed by `config/p3_literals.tsv`/`tools/p3/check_literals.py` (the audit of this phase; the build fails on a new unreviewed literal).
6. VU0/COP2 (213 functions), the 51 library names with no identical P3 twin, the TIMER0 constants, the exit glue, the SDL3 gamepad names in `pad_sdl.c`, saves.

## Debugging recipes of this phase (outside the repo, `<work>`)

`gdb_steps.sh FUNC N HITS` (`next` through a generated override: its `-g1` line numbers are the override's), `gdb_attach_state.sh SECS` (backtrace of the running process after a hang),
`run_rc.sh SECS` (rc, the log without noise, the crash frames symbolised), `arity_audit.py` (translation arity against the P4 twin), `P4PC_KT_DUMP=1` (the kernel thread table after
20,000 device polls: `kt_pick`/`kt_idle` hangs are a thread asleep that nothing wakes). A hang in `p4pc_poll_devices` with every server thread `WAIT sleeping` means the
VBLANK handler chain does not reach `ADXM_ExecVint`.

## The P4 RenderWare library (the decision of this phase)

P3 and P4 use the identical RenderWare 3.7.0.2 (chunk build 55). P3's decomp has no clean RenderWare bodies (1,232 of the 1,242 unverified RW functions are Ghidra
output), so the P4 decomp's RenderWare units are built as a library, the way Izanagi builds them, and bound to the P3 retail addresses through the identical-twin map.

```
cmake -S . -B build -G Ninja -DCMAKE_C_COMPILER=clang -DP3_P4RW_DECOMP=<P4 decomp at Izanagi's pin 18016afe> -DP3_P4RW_IZANAGI=<Izanagi checkout>
```

Both are read-only checkouts used as build inputs; nothing of them is committed (`config/p4rw_units.txt` lists 89 unit *paths*). `git archive 18016afe` of the P4 decomp
gives the pinned tree (a local Izanagi checkout's HEAD is a sibling history with 101 differing files).

1. **Mirror and compile** (`cmake/p3/065-p4rw.cmake`). Izanagi's own `gen_port.py mirror` runs on the P4 decomp (about 50 s), with Izanagi's overrides, config and
   headers; the 89 RenderWare units (`src/renderware/**`, `src/rw/*`, the RenderWare span `src/promoted/code1_0038..0041`; where `src/rwclean` is used it comes along through
   Izanagi's `rw_clean.json`, which is empty by default) are compiled as an OBJECT library `p4rw_raw` with `-I<Izanagi>/include` first, the EE float launcher and Izanagi's per-unit flags. Nothing
   is spliced into a P3 unit and none of the P3 mirror's prototype passes sees them.
2. **Own namespace** (`tools/p3/p4rw_bind.py`). P3 and P4 share the address range, so `func_003e8110` means two functions. Every library symbol is renamed `p4rw_<name>` in the
   objects (`objcopy --redefine-syms`); host libc and port (`p4pc_*`, `p4gl_*`) names are left alone.
3. **Binding through the twin map.** The tool reads the P4 symbol files, the `// FUN_<addr>` markers and `#define Name func_<addr>` aliases of the mirrored units, the twin map's P4
   names, and writes `p4rw_bindings.tsv`: **959 exports** (a library function is the identical twin of the P3 function at that address; the tables use it as the native when P3 has no
   compiled body there, and the P3 Ghidra draft / trap / non-matching carried override is stripped), **329 function imports** (the library's call to a P4 address becomes an alias of
   whatever P3 has at the twin), **275 data imports** (absolute symbols at the P3 address) and **51 names with no identical twin** (functions are logged traps `p4rw_*`, data
   zeroed library storage). In RenderWare a byte-matched P3 function is also replaced by the library's twin: the library's module statics (`engineTKList`, ...) are private to its translation
   units, so every function that touches one must come from it.
4. **Data twin map** (`tools/p3/datamap.py`, `tools/p3/data/datamap2.tsv`, addresses only): identical twin functions aligned instruction by instruction, `%hi/%lo` and gp-relative
   references both. 3,431 P4 data addresses (the older symbol-only map had 549; the RenderWare engine block 0x008872E0 -> 0x00960070 and every module struct and free-list word come out of this).
   Checked against both ELFs: 85 of 91 initialised words equal, the other 6 are pointers. `tools/p3/data/p4rw_manual.tsv` has the reviewed pairs the map cannot give (stubs, ports natives).
5. **Literals** (`tools/p3/p4rw_literals.py`): 1,197 `0x00xxxxxx` P4 address literals in the mirrored units (the overrides write `*(P4ListAllocFn *)0x008873F0`) are rewritten to the P3
   address (exact twin only; gp-relative expressions `0x007690F0 - 21552` and `P4_GP_WORD(-21848)` are folded to their P4 address first, because the displacement is a P4 distance). 30 remain (plain
   constants like 0x400000 and 11 jump-table words), listed in `p4rw_literals_unmapped.tsv`.

The five carried overrides that never compiled against P3 (`0049a400` RpWorldCreate, `00488d40`, `00489f20`, `00495a30`, `004f7f40`) are now the library's own twins (`func_003c9eb0`,
`func_003b6e70`, `func_003b8050`, `func_003c5510`, `func_004165a0`: Izanagi's override files spliced in their P4 units); RpWorldCreate runs.

CRI: the same approach applies (the CRI span `src/cri`, `libadxe`, `re4`); it is not wired yet because the boot has not reached a CRI trap that the platform natives do not already cover.

## The literal translator (`tools/p3/mips2c_ee.py`) and the generated overrides

`tools/mips2c.py` (Izanagi's libm lifter) is generalised into `tools/p3/mips2c_ee.py`: a literal R5900 -> C translator for ordinary game and vendor functions, driven by specs
(`tools/mips2c/p3_*.spec`: `func <addr>`, `sig`, `jt`), reading the retail ELF (a runtime input) and writing **`overrides/<addr8>.c`, one per address, with the LicenseRef-reconstructed header,
never hand-edited** (`python tools/p3/regen_ee_overrides.py` regenerates all of them; 46 files today from 46 spec lines). It has its own R5900 decoder (spimdisasm cannot print `sqrt.s`), and
translates instruction for instruction:

- every general register is a 64-bit local (`R[n]`, `RH[n]` for lq/sq), floats are `F[n]` plus ACC and FCC; HI/LO and HI1/LO1 (the MMI pipeline-1 `mult1/div1` gcc emits); branches are gotos, delay slots and
  branch-likely nullification run as the hardware runs them; `break` traps;
- addresses in registers are guest addresses: every load and store is `P4_G2H(addr)` (identity on i386), gp is `EE_GP`, the stack is a local array whose guest address is `P4_H2G(frame)` (every
  `addiu sp, sp, -N` is executed literally), so the code also builds for 64-bit hosts (`include/p4pc/ee_game.h` has the helpers);
- `jal`/`j` to another function call `func_<addr8>` through an asm-label declaration (`extern T p3c_<addr8>(...) __asm__("func_<addr8>")`: the tables bind it to the P3 native, the P4 library function or
  the trap that owns the address; the declaration cannot clash with a unit's prototype), `jalr` calls the guest function pointer in the register (`P4_FN_G2H`). Arguments are the EE argument registers
  (a0..a3, t0..t3, f12..), the result v0/f0; a callee's signature is inferred from the registers the caller defined since its previous call (and merged over all the functions of a run: a unit holds
  several overrides and declares each callee once), the translated function's own from a liveness analysis of the argument registers, raised to the arity of the decomp's typed callers (not a Ghidra
  `param_N` prototype); `sig` lines override;
- float operations are plain C operations: the mirror's launcher (`tools/ee_float_cc.py`) and the EE float mode give them the EE's rounding.

A retail function the decomp has no `// FUN_<addr>` marker for is tagged `P3_UNMARKED`; `tools/gen_port.py` appends such an override to a compiled unit and the tables bind `func_<addr8>`.

Specs: `p3_rwext.spec` (the P3 RenderWare extension chain `FUN_004aa6c0`, `004aa550`, `004a9f20`, `004aa390/3d0/410`, `004aaa60`, `004aad50`, `004aae60`, `004a9d80`, `004ac5f0/870`, `004a5400`, `004a9330`, `004a9490`,
`004adb80`, `004b1090`, `004b6350`), `p3_rwplugins.spec` (the plugin constructors/destructors `00490ca0/cc0/cd0/cf0` the decomp has no symbol for), `p3_cri.spec` (24 CRI start-up functions: ADX/SJ/DTX/PS2RNA,
added by `<work>/addspec.py` as the run traps on them). The hand-written `p3_rw_extra.c` is gone: its function is generated too.

**`p4rw_func_003bf1a0`'s two candidates.** P4 `func_003bfdf0` and P3 `func_004915c0` are the same code: two plugin registrations whose constructor/destructor pairs the `lui`/`addiu` pairs name in order
(`003bf1a0/1c0` and `003bf1d0/1f0` against `00490ca0/cc0` and `00490cd0/cf0`; the P3 pair at `0x00490ca0` is first in both). `p4rw_manual.tsv` binds `003bf1a0 -> 00490ca0` and `003bf1d0 -> 00490cd0`; the four
P3 functions are translated (`p3_rwplugins.spec`), and the trap is gone.

## Other fixes of this phase

- **Named retail data**: the decomp *defines* some retail data under its real name (`RwGlobals rwGlobals;`, `Battle *gBtl;`: 69 definitions in 16 units) and the matching build's link script puts it at its retail address;
  the host link gave it host storage that no address-named access saw (`kwlnInitRenderer` called `RwMalloc` through a host `rwGlobals` while the library had filled the engine block at 0x00960070).
  `p3_mirror.externalize_named_data` turns those definitions into `extern`s (the tables place them at the retail address; the retail image holds their initial values).
- The tables step lets the library's address-less imports alias P3 names; the mirror's `externalize_retail_data` covers `D_`/`DAT_`/`iGp` names, the new pass the named ones.
- `src/movie/mwply.c`: `func_0057f768` = `mwPlyInitSfdFx` (the Sofdec init the player does not need). `src/platform/p3_iop_stubs.c`: `sceSifBindRpc` (`func_00507050`: the bind always succeeds, the server field
  gets the id) and `sceSifAllocIopHeap` (`func_0050b620`, served from the sound driver's IOP heap table).
- Build hygiene: the WSL sync deletes removed files (a deleted override had survived in `~/orp/src` and kept an old mirror alive); a removed override needs `touch config/vendor_drafts.txt` to rerun the mirror.

## Trap by trap

| # | Trap / failure | Bound by |
|---|---|---|
| 1-4 | `sceSifInitRpc` ... malloc | part 1: `overrides/00197030.c` (no IOP), 150 re-addressed natives, heap relocation (+0x72EC0) and `SetupHeap`, `sceDbcInit` |
| 5 | `RwEngineInit` and its ~35 callees | the library (`RwEngineInit`, `RwEngineOpen`, `RwEngineStart`, `_rwPluginRegistry*`, `RwFreeList*`, `RwCamera*`, `RpWorld*`, `RpLight*`); the 25 drafts of part 1 are inert (stripped: library twin) |
| 6 | `func_004e2b70` (sky2 device dispatcher) read as a string word | **`retail_fnptr_words.txt` marked the pointer word 0x0077F0F4 (bytes `p+N\0`) as a string literal**: the table keeps the value of string-looking words now (`<addr> s <value>`; 626 rows) and patches them when the value is a known function: 2,627 words patched |
| 7 | `_rwDeviceGetHandle`, `RwFrameRegisterPlugin`, `RpGeometryOpen` ctor, Im3D creators, plugin ctors | `p4rw_manual.tsv` (names without symbol, 168 re-addressed SDK natives, 5 shape-identical twins `0x003c1d00 -> 0x00492de0` ...); `func_004f72d0`/`func_004f72f0` (`jr ra; li v0,1`) in `rw_plugin_wrappers.c`; **Orpheus' `P4_GPDATA(type, 0xb700)` macros carried P4 gp displacements behind retargeted names** (`iGpffffbb70` stored the 0x507 module offset at the wrong word): 11 macros and 4 raw displacements fixed |
| 8 | `RwEngineStart` returned FALSE (ctor 0x507 failed), then `RpWorldCreate` through a NULL free list | fixed by 7 |
| 9 | P3-only RenderWare (src/rw/rpworld.c, rt2d.c; no P4 twin): `func_004aa550`, `004a9f20`, `004aa390`, `004aa3d0`, `004b6350` and their callees `FUN_004b1090`, `004ac870`, `004a5400`, `004a9330`, `004adb80`, `004aa6c0`, `004aa410`, `004aaa60`, `004ac5f0`, `004a9490`, `004a9d80`, `004aad50`, `004aae60` | Ghidra drafts first (wrong: arrays read as pointers, `jalr` argument registers lost), then the literal translation `overrides/<addr>.c` from `tools/mips2c/p3_rwext.spec` (section above): `kwlnInitRenderer` completes |
| 10 | CRI start-up: `func_0057f768` (mwPlyInitSfdFx), `func_0054cfe8`, `func_00537790/770`, `func_005642d0`, `func_00564528`, `func_00559aa8`, `func_00560298`, `func_0055f748`, `func_00507050` (sceSifBindRpc), `func_0050b620` (sceSifAllocIopHeap), `func_0054cb78`, `func_00559718` | the translated CRI functions of `p3_cri.spec` plus the natives of `p3_iop_stubs.c` / `mwply.c`; `DTX_Create` -> the IOP DTX server's RPC (`SJX_Init can't create DTX`) is solved by not reaching it (ADXRNA -> AXRNA, rows 11-20 above) |

## Mechanics worth knowing

- `config/vendor_drafts.txt`: `addr` rows enable a vendor draft; `deny` rows never; an address bound to the library is stripped before either. `config/vendor_decls.txt` declares callees of enabled drafts.
- `gen_port.py tables --p4rw-bindings`: `native_for` falls back to the library export; a P3 undefined API name (`RwFrameRegisterPlugin`) aliases `p4rw_<name>`; `call_traps.txt` drift ignores names the library provides.
- Build in WSL: `~/orp/src` is rsynced from the Windows checkout (excluding `.git`, `decomp`), the P4 pin is `git archive`d to `~/p4pin`, Izanagi to `~/izroot`; `cmake -S src -B build -DP3_P4RW_DECOMP=~/p4pin -DP3_P4RW_IZANAGI=~/izroot`.
- Debugging used `gdb -batch` with return-site conditional breakpoints (`break *<addr after call *%eax> if $eax == 0`) to find which RenderWare constructor failed; `p4rw_*` symbols and debug line tables
  (`-g1`) of the mirrored units make the library's frames readable.

## Tools used (outside the repo, in `<work>`)
`fn3.py` (P3 asm of an address), `dis.py` / `xref.py` / `lits.py` / `susp.py` (words, callers, the data addresses a P3 function forms, P4-looking literals of a source file; all read the retail ELF), `gdbw.sh` (a write watchpoint on a guest word), `gdbattach.sh` (backtrace of every thread of a running p3pc), `gdbpre2.sh` (a gdb script after a break at the entry), `rounds2.sh` + `addspec.py` (hit trap -> spec line -> regenerate -> build -> run), `tr43.py` (P4 -> P3 interpolation of the twin map's offset runs + instruction-shape score), `shapeall.py` (P3 functions with the same masked shape), `valdata.py` (compares initialised
words of both ELFs at the mapped data addresses), `bq.py` (queries `p4rw_bindings.tsv`), `wk.sh`/`runp3.sh`/`gdbcmd.sh`/`gdbpre.sh` (build, run, gdb), `rounds.sh` + `enable_traps.py` (hit trap -> enable draft).
