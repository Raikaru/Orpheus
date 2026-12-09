# Twin-map audit: rows that are not unique by shape (audit/literals)

`tools/p3/data/twinmap.tsv` pairs a Persona 4 function with a Persona 3 function when their instructions are equal once address fields are masked. That is a
*shape* test. 8/16/24/32/48-byte functions (the module `Open`/`Close` pairs, `lock`/`unlock` wrappers, getters, `addiu sp; sd ra; ld ra; j callee; addiu sp` tail
calls: 119 Persona 3 functions share the last shape alone) repeat by the hundred, so several Persona 4 functions claim one Persona 3 function, and the map picked
one **by order**: 805 rows are `norm-exact-ambiguous` (low confidence, not used) and 1,482 `norm-exact-ambig-resolved` (medium, **used** by the retargeter, the carried
overrides, `port_symbols*.txt`, `native_names.txt` and the P4 RenderWare library's bindings). The identity of such a function is not in its bytes; it is in its context.

## Method (`tools/p3/twin_audit.py`, output `tools/p3/data/twin_audit.tsv`, addresses only)

Anchors are the exact, high-confidence twins of 32+ bytes whose Persona 3 function no other Persona 4 function claims (4,268). For a row P4 -> P3 three kinds of
evidence are read off both executables:

1. **E1 call sites (callee identity).** An anchored caller pair calls the Persona 4 function at instruction *i*; the Persona 3 caller calls *some* function at the same
   instruction. The callee the aligned call sites agree on is the twin. (`func_005319c8`: seven callers agree it is Persona 4's `0x004bd658`.)
2. **E2 callees.** Every call/tail call inside the Persona 4 function whose target is anchored must be the call the Persona 3 function makes at that position
   (an `addiu a0, 3; j svm_lock` wrapper is the twin of the wrapper that jumps to the *twin* of `svm_lock`, with the same constant).
3. **E3 data.** Every address the Persona 4 function forms that the anchors map must be the address the Persona 3 function forms there; `li` constants must be equal.

A row is **confirmed** (agreeing evidence, none against), **fixed** (the evidence selects exactly one other function of the same shape class), **conflict** (evidence
contradicts it and selects none) or **unconfirmed** (nothing anchored calls it, nothing it forms is mapped). Confirmed and fixed rows become anchors for the next round (a
fixpoint in four rounds).

## Result (2,287 rows)

| | confirmed | fixed | conflict | unconfirmed |
|---|---|---|---|---|
| `ambig-resolved/medium` (1,482) | 1,074 | 1 | 37 | 370 |
| `ambiguous/low` (805) | 149 | 94 | 141 | 421 |

By shape, `ambig-resolved` 24-byte rows: 196 confirmed, 23 conflict, 32 unconfirmed (8: 73/1/71, 16: 107/7/94, 32: 54/2/75, 48: 124/4/21, other sizes 520/0/77).

**Rows that feed something** (297 `ambig-resolved` rows are reached by `port_symbols*.txt` 10, `native_names.txt` 16, the library's exports/imports 24, and natives
and overrides in `src/` and `overrides/` that name the Persona 3 function 278): 282 confirmed, 9 unconfirmed (listed below), 6 conflicts.

### Conflicts and what was done

| P4 -> claimed P3 | what the evidence says | action |
|---|---|---|
| `004bd628`, `004bd640` -> `005319c8` | the ACS lock wrappers `004bd628/640/658` all claimed `005319c8`; E1: seven callers agree only `004bd658` is it (the others tail-call SVM functions `0x4f0638`/`0x4f06b0`, whose twins are `0x5649a8`/`0x564a20`, not the `0x5649c0` that `005319c8` jumps to) | both rows demoted to `ambiguous`; `acssnd.c`/`acs_step.c` already use `func_005319c8` for the right one |
| `004de2c0` -> `00531a10` | E1: 23 callers agree the AIXP error report is `00552630`, not the ACS one | row fixed to `00552630`; `aixp.c`'s native is now `func_00552630` (it was the P4-named `p4only_func_004de2c0`) |
| `004cc9e8` -> `00540d40`, `004e9e38` -> `0055e190` | the unlock of a lock pair claimed the lock's twin (E1: `00540d58` / `0055e1a8`, the jumps to `func_00564990` vs `func_00564978`) | rows fixed; `p4rw_manual.tsv` has the same two (and `004de2c0`, `004d9cd8`) fixed |
| `004d3118`, `004d36b8` -> `00547598` | two Persona 4 functions claim one Persona 3 function; neither verifies | both demoted |
| `004cd958` -> `00541cc8` (ADXRNA_SetStmHdInfo) | the evaluator disagrees on its callee (`0x4ed2d0` -> `0x561518`, an anchor three PS2RNA wrappers share); M2 read the retail wrapper block order and fixed the slots by hand, which stands | kept; verdict stays `conflict` in `twin_audit.tsv` |
| 29 more `ambig-resolved` conflicts (`004cb450..004cb4e0` seven ADXM wrappers onto `0053f618`, `004f85a8/8630` onto `0056ca60`, ...) | collapsed claims or callee mismatch | demoted (33 rows in all, with the four above); none is used by a binding |

### The `p4only_func_*` natives (call sites that were left as traps)

41 Persona 4 function addresses are still named `p4only_func_XXXXXXXX` in `src/` (156 tokens): natives and call sites whose twin was ambiguous in M1. E1 settles seven:
`004bd6a0` -> `00531a10` (38 callers; **31 tokens in `acs.c`/`acssnd.c`/`acs_step.c` called a trap**: the ACS error report, a thunk the decomp compiles), `004de2c0` -> `00552630` (23), `004cc9d0` -> `00540d40` and `004cc9e8` -> `00540d58` (the ADXM lock/unlock that `ahx.c`/`pl2_attach.c` called as traps),
`004e9e20` -> `0055e190` (the decomp's own thunk; the duplicate native is gone) and `004e9e38` -> `0055e1a8` (mfCi lock/unlock in `ci_mf.c`), `004f10f8` -> `00565468` (`SVM_ExecSvrFunc(7)`). They are renamed to the Persona 3 names.
Left (no, or one, agreeing call site; `adxf_*`/`rofs_*` are in the uncommitted work of an earlier batch): the other 34.

Found the same way: `ahx.c`'s native for Persona 4 `004d9cd8` (the AHX default extension key) was bound to `0057bf08`, the ADX library's third copy; the call sites of the AHX code call
`0054e048`, which keeps the counter at `0x007973A0` and the string at `0x007C3138` (the same for `004d9d48` -> `0054e0b8`). Both AHX natives are now at the AHX addresses and the third copy's natives stay at `0057bf08/78`.

### Not confirmed (listed, not changed)

- 9 fed rows without evidence: `004c1a68` -> `00535dd8`, `004cd620` -> `005419c0`, `004de140/148/160` -> `005524b0/b8/d0`, `004e39b0` -> `00557d20`, `004e52d8` -> `00559648`, `004e9fa8` -> `0055e318`,
  `004edeb0` -> `00562220`: nothing anchored calls them; their bytes are as ambiguous as any of the 790 other unconfirmed rows.
- `p4rw_manual.tsv`: 179 code rows; E1 confirms 79, 95 have no call-site evidence (SDK natives matched by instruction shape and address-offset runs), 5 differed (four fixed above).
- `datamap2.tsv`/`addrmap.tsv` data rows come from the same pairs: the rows that collapse several Persona 4 addresses onto one Persona 3 address (5 ADX key counters onto `0x007B2E10`, six
  RenderWare module getters onto `0x007CE7F4`, ...) were demoted to conflicting (see `literal-audit.md`); the library's data imports for those six are unmapped until their
  Open/Close wrappers are identified by context (`E1` has no anchored caller for them).
- The 94 `ambiguous` rows that the audit would fix are recorded in `twin_audit.tsv` (`fixed`, `audited_p3`) and **not enabled**: enabling a method in the retargeter binds
  more natives and library functions, which needs a boot to judge.

Reproduce: `python tools/p3/twin_audit.py --p3-elf SLUS_216.21 --p4-elf SLUS_217.82` (the executables are inputs).
