/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native CRI audio (docs/p3/AUDIO-NATIVE.md): clean C that serves the retail CRI ADX/ADXT/SJ/ADXSTM entry points in place of the
 * literal translations of the retail instructions (overrides/, tools/mips2c/p3_cri.spec).
 *
 * Selection. `P3_NATIVE_ADX` (environment, read once):
 *     unset / 1 / on / all   every native subsystem
 *     0 / off                the translations only
 *     dec,sj,...             the listed subsystems (comma separated; see P3N_* below)
 *     shadow                 every native runs beside its translation on the same input and the two results are compared; the game keeps the
 *                            translation's results (only leaf functions with no state of their own are shadowed; the rest run translated)
 *     shadow:dec,...         the same for the listed subsystems
 * A translated function with a native replacement carries `native=<subsystem>` in its spec line; tools/p3/mips2c_ee.py then emits a
 * dispatcher: `func_<addr>` calls `p3n_<addr>(args, oracle)` when p3nat_on("<subsystem>") and the translation `p3tr_<addr>` otherwise. The
 * oracle argument is the translation of the same function (NULL is never passed; a native that cannot shadow ignores it).
 *
 * Guest memory (docs/port64.md): objects the game shares with the retail code keep their retail layout in guest memory; their pointer fields
 * are 4-byte guest words and are read through P4_G2H / written through P4_H2G. Natives take host pointers for buffers and plain integers
 * for numbers, never a host pointer squeezed into an integer parameter. */
#ifndef P3_NADX_H
#define P3_NADX_H

#include <stdint.h>

/* The subsystems: a bit each (the spec lines and P3_NATIVE_ADX name them "dec", "sj", "stm"). */
#define P3N_DEC 1   /* ADX frame decoders, predictor coefficients, header readers, ADXPD */
#define P3N_ADXB 8  /* the block decoder (ADXB) */
#define P3N_ADXSJD 16 /* the stream-joint decoder (ADXSJD) */
#define P3N_SJ 2    /* stream joints: SJMEM, SJRBF, SJUNI, chunk helpers */
#define P3N_STM 4   /* ADXSTM, ADXF, CVFS file streaming */
#define P3N_ADXT 32 /* the ADXT talk handle */

/* Non-zero when the subsystem runs natively or in shadow mode; `addr` is the retail address of the function asking (counted when
 * P3_NATIVE_ADX_LOG is set: `p3nat: native <addr>` on its first call, the counts at exit). */
int p3nat_on(unsigned subsystem, unsigned addr);
/* Non-zero when the subsystem is in shadow mode (compare against the oracle, return the oracle's results). */
int p3nat_shadow(unsigned subsystem);
/* Path coverage (P3_NATIVE_ADX_LOG): `what` names a branch of a native; its first use is logged and the counts are printed at exit. */
void p3nat_cover(const char *what);
/* Shadow bookkeeping: `what` names the function; one line for the first `limit` mismatches of each function, a summary at exit. */
void p3nat_shadow_result(const char *what, int mismatch, const char *detail);

#endif
