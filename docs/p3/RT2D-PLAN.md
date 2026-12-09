# Rt2d and the Persona 3 RenderWare extension, clean-room: plan

Status: **plan only, no clean code yet** (an earlier batch, Dec 2026). The function list is `docs/p3/rt2d_functions.tsv`.

## What the program has

Persona 4 has no Rt2d; Persona 3 does. The census of Izanagi's pin (`src/rwclean/facts/rw_inventory.tsv`, "p3only") puts every RenderWare function with no Persona 4 twin in the decomp units `src/rw/rt2d.c`
(108 functions) and `src/rw/rpworld.c` (159, the Persona 3 world extension), and the port runs them as generated literal translations (`tools/mips2c/p3_rwext.spec`, 235 rows, `overrides/<addr>.c`), a few matched decomp C functions and
one hand override.

| group | functions | bytes | translations | decomp C (matched) | other |
|---|---|---|---|---|---|
| **Rt2d** (`src/rw/rt2d.c`, 0x004B0360..0x004BDA10) | 108 | 25,600 | 81 (23,968 bytes) | 26 (1,216 bytes, 8..96 byte leaves) | 1 hand override (0x004BDA10, 416 bytes) |
| P3 world extension (`src/rw/rpworld.c`, 0x0045EC00..0x004AFFE0) | 159 | 62,368 | 108 (45,808 bytes) | 26 | 25 |
| the rest of the 235 spec rows (rwplcore 5, rwcore 4, rtanim 2, others) | 46 | | 46 | | |

Which of them run (a first-call counter in every translation of the two groups, `P3_HIT=1`, binary from a scratch branch, not committed; routes: title flips 900-2500, new game to 4/18, 4/18 to the Tartarus battles):

* Rt2d translations: **67 of 81** run on the a1 and Tartarus routes (19,792 of 23,968 bytes), 3 on the title route. The 14 that never run: 0x004B1870, 0x004B1B00, 0x004B24C0, 0x004B3030, 0x004B3610, 0x004B39F0, 0x004B3DE0, 0x004B3F50,
  0x004B43C0, 0x004B56D0, 0x004B59B0, 0x004B5B50, 0x004B6270, 0x004B62A0 (0x004B5B50 is the one whose translation called 0x004B56D0 and 0x004B59B0 with no arguments, found by the arity check).
* World-extension translations: **78 of 108** (27,296 of 45,808 bytes); 22 on the title route.
* The matched C functions cannot be counted by the translation counter (they are decomp code): they are the 8..96-byte leaves (accessors) of the same objects.

The game reaches Rt2d from `h_cutin.c` (0x00111610, 0x00111C50, 0x00111CB0, 0x00111D60: the cut-in), `h_sfdply.c` (0x0010A860, 0x0010BB00, 0x0010C7D0: the movie task opens and closes it), `Kwln/kwln.c`
(0x00197350), `mdlManager.c` and `k_fldrc.c`; everything else in the group is reached through object function tables built at run time (a function-pointer constant stored into an object: 7 translations form such
pointers), which is why only 14 of the 108 have a caller outside the group.

## Structure of the group (from the program's call graph and the function-pointer constants, not from any SDK text)

* **the path fill** (0x004B0360..0x004B0FA0): 7 functions, 3,312 bytes (not a "path flattener": a polygon triangulator, found with the pilot); an internal component, its only outside caller is 0x004A6630 (the world extension).
* **the object system** (0x004B11F0..0x004B62A0): one connected component of **89 functions, 20,704 bytes**: object and list management, brushes and shape/path data, scenes, the stream readers (a block-type dispatcher
  reading chunk data into those objects) and what looks like the animation (maestro) side; 56 of the 89 run on a route.
* **singletons**: the open/close pair the movie task uses (0x004B6350 and 0x004B6500), the device open/close helpers (0x004B1050, 0x004B1090, 0x004B1100, 0x004B11A0), four leaves, 0x004BDA10.

The function *names* are not in the program; the plan resolves them from the public Rt2d API (names, signatures, documented behaviour) against the call sites, the data layouts and run-time behaviour (below), and records the
result in a facts table (`src/rwclean/facts/rt2d_p3.tsv`: address, role, API name, evidence), exactly as `rw_inventory.tsv` records census facts.

## Clean-room rules for this work (docs/rw_clean.md, "Clean-room rules")

Inputs: the RenderWare public API (Rt2d/Rp headers' names, signatures, documented behaviour), the game's call sites (the decomp's game code, which is not SDK code), struct sizes, offsets and data addresses as interoperability facts
(numbers), and the retail program as a black box. Behavioural oracle: the generated translation of each function **run** (shadow mode: native and translation on the same inputs, every output compared), and the retail instructions
in the R5900 interpreter (`tools/mipsdiff/ovdiff.c`, docs/override_diff.md) where a function can be driven in isolation. Not read while writing a function: the text of the translation being replaced and the SDK-derived decomp units
(`decomp/src/rw/rt2d.c`, `decomp/src/renderware`), `overrides/` bodies and `src/platform/rw_*.c` in the RenderWare span; the function is written from the API contract, the layout facts and the recorded behaviour, then
compared. Where the retail arithmetic is what defines the behaviour (curve flattening tolerance, colour and interpolation math) the clean code is written to the observed numbers, with the observation (inputs and outputs) in the
test, not the instructions.

## Architecture and binding (rwclean's conventions)

* A new subsystem `rt2d` in `config/rw_clean.json` (`units`: `src/rw/rt2d.c` and the translations it retires; `sources`: `src/rwclean/rwc_2dpath.c`, `rwc_2dbrush.c`, `rwc_2dshape.c`, `rwc_2dscene.c`, `rwc_2dmaestro.c`,
  `rwc_2dstream.c`, `rwc_2dcore.c`; headers `rwc_2d.h` next to `rwc.h`), MIT, compiled as mirror units (EE float rewrite, 64-bit guest-word rewrite), `// FUN_xxxxxxxx` markers binding definitions to retail addresses.
* **Ids for P3-only functions.** The layer's function id is the Persona 4 address; these functions have none. Proposal: an id in a reserved range that cannot be a Persona 4 address (the neutral id is `0x80000000 | <Persona 3
  address>`, written `// FUN_804B0360`), `bind/p3.h` supplies the map for them (and `p3_fns.tsv` rows with method `p3only`), `tools/rw_clean_bind.py` and the mirror's marker pass need to accept it. This needs Izanagi's agreement (it is
  the first game-specific id range in a game-agnostic layer); the alternative is `bind/p3.h` carrying a per-game id table with the marker text `// FUN_P3_004B0360`.
* **Data.** The module bookkeeping (engine block offsets of the Rt2d module's globals, its plugin ids, free lists) goes into `bind/p3.h` as `RWC_*` names, as the vector/matrix modules' did; no other file names a data address.
* **Orpheus side.** `config/rwclean/bind/p3.h` and `p3_fns.tsv` grow the rows; the generated translations and the matched decomp C functions at owned addresses are stripped by the existing mechanism ("one provider each").

## Method (per function group)

1. **Identify** (facts table): role, API name, object layouts (sizes and offsets from the call sites' allocation sizes and field accesses of the *game's* code and from runtime snapshots), evidence column.
2. **Dispatch switch during development**: each function gets `native=rt2d` on its spec row (the mechanism of the ADX work: `P3_NATIVE_ADX=rt2d`, `P3_NATIVE_ADX_SKIP`, per-function shadow), so the clean function and its translation live side by side in one binary
   and a route can run either, or both on every call.
3. **Unit checks in rwclean's harness style** (`tools/mipsdiff/cases.py`/`ovdiff`, recorded-behaviour tests): pure functions (path flattening, interpolation, bounding boxes, colour math) fuzzed against the oracle including +-0 and
   edge inputs; stateful ones driven through object lifetimes (create, edit, stream-read, render, destroy) with every byte of the objects compared.
4. **Routes**, same binary with the switch on and off, the three routes (title, a1, Tartarus): audio sample-exact, game-state timing lines identical, **screenshots identical** (`tools/p3/shots_cmp.py`) at the frames where Rt2d draws
   (cut-ins and the movie overlays; the capture frames are chosen from the P3_HIT first-call flips), plus the lockstep/digest runs the layer's other gates use. Functions that run on no route (14 of 81) are covered by the unit checks only
   and listed as unproven.
5. **Finalise**: rows to `rw_clean.json`, translations deleted, matched C stripped, the three builds (Linux i386, Windows i386, x64) and the seam/alias/abi checks, then upstream to Izanagi's `src/rwclean` (the Rt2d sources are game-agnostic;
   the Persona 3 ids and data are in `bind/p3.h`).

## Order and sizes

| step | content | functions | bytes |
|---|---|---|---|
| M1 | facts table: roles, layouts, API names for all 108 | 108 | 25,600 |
| M2 | path fill (polygon triangulation, one recursive function): DONE as the pilot, docs/p3/rt2d_facts.tsv | 7 | 3,312 |
| M3 | leaves and object bookkeeping (the 26 matched C functions, lists, brush/state objects) | ~40 | ~5,000 |
| M4 | shapes and scenes (create, edit, render, destroy) | ~25 | ~7,500 |
| M5 | stream readers (chunk-type dispatcher and the object readers) | ~15 | ~5,500 |
| M6 | maestro / animation side | ~15 | ~3,800 |
| M7 | open/close, singletons, binding, finalise, upstream | 8 | ~900 |

(Sizes of M3-M6 are estimates until M1 names the functions; M1+M2 together are the checkpoint to report.)

## The world extension (rpworld.c, 159 functions)

It is Persona 3's own renderer code (the `kwln` pipelines and the primitive/sprite batch lists around 0x004AA550/0x004AA6C0, which the movie task and the world open build; 54 of the 159 have outside callers; 78 of the 108
translations run). It has no public API to clean-room from, so it is not game-agnostic and not a candidate for `src/rwclean`; the plan keeps it as a **second, Persona 3-local phase** (`src/p3rw/`, same method) after Rt2d, unless the
parent wants it upstreamed too.

## Open questions

1. The id scheme for P3-only functions (above): Izanagi's decision.
2. Whether the translations may be *read* to resolve ambiguities (behaviour the API does not document), or only run: the rules as written allow running; the plan assumes **run only**, with the retail interpreter as the second oracle.
3. Is the world extension in scope for upstreaming?
4. Screenshot gate: which frames. Proposal: the first-call flips of the Rt2d functions per route (from `P3_HIT`), captured as `P4PC_CAPTURE_FRAMES` at those flips and the 20 flips after.


## Pilot result: the path fill group (0x004B0360, 0430, 0560, 08C0, 0B10, 0DF0, 0FA0; Dec 5 2026)

**What exists.** `src/rwclean_rt2d/rwc_2dtri.c` and `rwc_2d.h` (323 lines, MIT, rwclean style: `// FUN_P3_<addr8>` markers, layouts asserted, no address in the sources; the allocator slots and the module record
are bound in `devshim/rwc.h`, which the layer's `bind/p3.h` replaces), the dev glue `p3_rt2d_glue.c` (the dispatchers of the 7 translations call the clean functions when `P3_NATIVE_ADX` selects `rt2d`; `shadow:rt2d` runs
both on every call and compares), the facts table `docs/p3/rt2d_facts.tsv` (one row per function, evidence, status: all proven), the tools (call recorder, data-access trace, started-engine probe, hypothesis lab; src/devtools,
tools/p3/gen_rec_stubs.py). The translations are NOT deleted and the natives are off by default; nothing of this is on main yet except the doc.

**Proof, all i386 (remote pipeline, TURBO, the translation as oracle).**

| check | result |
|---|---|
| probe differential, corner turn 0x004B0430 (300 adversarial cases incl. 1-2 ulp near-collinear) | clean variant 300/300 (the plain cross product 284: the unit-vector form matters) |
| probe differential, point-in-triangle 0x004B0560 (270 cases) | 270/270 (plain cross product 265) |
| probe differential, whole fill against the clean fill, random polygons (star, spiky, deep notch, coarse integer grid with collinear/repeated points, clockwise) | 200/200 and 200/200 identical (triangle count and every index) |
| shadow on the New Game route (a1, 560 s): turn / where / fill | 65,536 / 524,288 / 1,024 calls, 0 mismatches |
| a1 route, clean fill vs translation, captures at the 67 fill flips + 5 + 20 (201) | 201/201 identical, timing lines identical (4426) |
| a1 route, captures every 1000 flips 1000..80000 (80), clean vs the fixed translation | 80/80 identical, timing lines identical |
| a1 audio window flips 14000..27000 | frames compared 20,820,800, differing samples 0 |
| Tartarus route (4/18 save): 24 fills, captures at flip, +5, +20 (72) and audio flips 0..46000 | 72/72 identical; frames compared 73,925,051, differing samples 0; first 5,288 timing lines identical (the native run went on longer) |
| title route: 17 captures (flips 900..2500) and audio | 17/17 identical; frames compared 2,562,560, differing samples 0 |

Not proven: the list mode of the path source (count -1) only runs in the shadow, not in the random probes; a path of 0 or 1 elements; the free of a NULL points array; the x64 build (the clean sources are i386: pointers in guest
structs are 4-byte words, which the layer's mirror rewrite makes for the 64-bit model; the dev glue is port code and does not); the menus and cut-ins that use Rt2d were not named, the captures are at the flips where the fill
actually ran on the routes (the first fill of the a1 route is flip 15397).

**Cost (one user, clock time from `date`).** 02:14 -> 06:19 = 4 h 05 min in total. Of that: tooling 45 min (recorder, trace, probe, lab: reused by every later group), the x87 translator bug found on the way (not Rt2d: 25 min to
find and fix, ~50 min of builds, route runs and checks, then the maintainers' x64 check and the push: 89e66f8 on main), the analysis and clean code of the 7 functions ~1 h 40 min, the route and shadow runs ~1 h 30 min (eight 8-10 minute remote runs, one at a time; the user
can do other work meanwhile, I did not). Effective rate for this group: 3.3 KB of retail code per ~3.3 h of contributor time including verification, excluding tooling and the detour = **about 1 KB/hour**; 0.5 h per function.
What made it fast: the group is closed (one outside caller), its output (an index list) is directly comparable, the translation is a perfect oracle that a differential can drive millions of times, and one fit (the split rule)
settled what reading could not. What the rate hides: two wrong theories cost ~35 min each (a hidden x87 state read as a data-dependent rule; a trace filter that hid a store through a stack pointer).

**Extrapolation to the 223-function component (68,384 bytes, 181 translations of 66,672 bytes, 137 of them run on the routes).** At the pilot rate: ~70 h. The remaining groups are likely slower than this one: stream readers (the
block-type dispatcher over bytes), the Maestro/Anim side (interpolation, many small float formulas whose bit-exactness only shows in screenshots), scene and brush objects with plugin and free-list state, and the code reached
only through object function tables (no direct caller, no isolated driver: it needs a started engine with the right objects). Planning at half the pilot rate: **~140 h**, then x64 and layer integration (the FUN_P3 binder, the
mirror rewrite, rw_clean.json, the three builds, upstream): +10-20 h. The 44 of the 181 translations that no route reaches (14 of them in rt2d.c) cannot be proven on a route: they get the probe differential only.

**Benefit.** (1) the 223 functions that are reconstructed-licence translations become MIT code that can go upstream (the pilot group's 1,123 translation lines became 323 lines of readable C with the algorithm written down); (2) the oracle work finds real bugs: the x87 leak (all i386 builds, 7 translations) came out of this pilot, and a clean function with a differential is the only reliable way to find the next one; (3) x64 gets
code that does not depend on the translator's register model; (4) the formats are documented (the path fill's outline contract, the module record, the allocation hints). What it does not buy: any visible change (all 8 route checks
are identical by construction), speed, or a fix of a game bug (the clockwise polygon that gives no triangles is retail behaviour and is kept).

**Decisions for the maintainer.** Scope (this group only, the Maestro/Anim side, or the whole component); whether natives ship before the layer integration (i386 only, off by default) or wait for `rt2d` in rw_clean.json and the
FUN_P3 binder (RWClean-3: tools-only change a local Izanagi checkout, 5bd5ab1741, after queue entry 001299); who does the x64 rewrite of the new sources.
