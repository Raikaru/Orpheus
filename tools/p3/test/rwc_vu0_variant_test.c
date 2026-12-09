/* SPDX-License-Identifier: MIT */
/* The port's variant of the clean layer's VU0 providers (config/rwclean/port/rwc_vu0.c) against the pin's rwc_vu0.c: the same memory results and the same register file
 * except the lanes the variant does not store (docs/p3/OVERHEAD-PLAN.md section 6, row 8). Operands cover the normal floats, zeros of both signs, denormals, all-ones exponents
 * (infinity, NaN) and the extremes; the matrix products also run with dst aliasing a or b, the arrays with the one-past-the-end read and an overlapping output.
 *
 * Build (any x86 clang, from the repository root; PIN = an Izanagi checkout at config/rwclean_pin.txt, IZ = Izanagi's include directory):
 *   clang -O2 -msse2 -mfpmath=sse -ffp-contract=off -I $IZ/include -I $PIN/src/rwclean -I config/rwclean '-DRWC_BIND_HEADER="bind/p3.h"' -DP4_DECOMP_UNIT=1 \
 *     -include stdint.h -include p4pc/vu0.h -DT_PIN -DrwcVu0MatrixProduct=pin_rwcVu0MatrixProduct -DrwcVu0MatrixMultiply=pin_rwcVu0MatrixMultiply \
 *     -DrwcVu0TransformPoint=pin_rwcVu0TransformPoint -DrwcVu0TransformPoints=pin_rwcVu0TransformPoints -DrwcVu0TransformVector=pin_rwcVu0TransformVector \
 *     -DrwcVu0TransformVectors=pin_rwcVu0TransformVectors -c -o pin.o $PIN/src/rwclean/rwc_vu0.c
 *   clang ... -c -o lean.o config/rwclean/port/rwc_vu0.c            (the same flags without the renames)
 *   clang -O1 -msse2 -I $IZ/include -I $PIN/src/rwclean -I config/rwclean ... tools/p3/test/rwc_vu0_variant_test.c pin.o lean.o -o t && ./t [iterations]
 * Prints `rwc_vu0 variant test: N cases, 0 mismatches` and exits 0. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <emmintrin.h>

#include "rwc.h"
#include "p4pc/vu0.h"

P4Vu0State p4pc_vu0;

void pin_rwcVu0MatrixProduct(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b);
void pin_rwcVu0MatrixMultiply(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b);
RwV3d *pin_rwcVu0TransformPoint(RwV3d *out, const RwV3d *in, const RwMatrix *m);
RwV3d *pin_rwcVu0TransformPoints(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m);
RwV3d *pin_rwcVu0TransformVector(RwV3d *out, const RwV3d *in, const RwMatrix *m);
RwV3d *pin_rwcVu0TransformVectors(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m);
void rwcVu0MatrixProduct(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b);
void rwcVu0MatrixMultiply(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b);
RwV3d *rwcVu0TransformPoint(RwV3d *out, const RwV3d *in, const RwMatrix *m);
RwV3d *rwcVu0TransformPoints(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m);
RwV3d *rwcVu0TransformVector(RwV3d *out, const RwV3d *in, const RwMatrix *m);
RwV3d *rwcVu0TransformVectors(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m);

static uint64_t rng_state = 0x9E3779B97F4A7C15ull;
static uint32_t rnd(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return (uint32_t)(rng_state >> 16);
}

static uint32_t rnd_float_bits(int wild)
{
    uint32_t k = rnd() % 64;
    uint32_t sign = (rnd() & 1u) << 31;

    if (!wild || k < 40) /* an ordinary value: exponent 100..150 */
        return sign | ((100u + rnd() % 51u) << 23) | (rnd() & 0x7FFFFFu);
    switch (k % 8) {
    case 0: return sign;                                    /* zero */
    case 1: return sign | (rnd() & 0x7FFFFFu);              /* denormal */
    case 2: return sign | 0x7F800000u | (k > 56 ? (rnd() & 0x7FFFFFu) : 0u); /* inf / nan */
    case 3: return sign | 0x7F7FFFFFu;                      /* largest */
    case 4: return sign | 0x00800000u;                      /* smallest normal */
    case 5: return sign | (1u << 23) | (rnd() & 0x7FFFFFu);
    case 6: return sign | (254u << 23) | (rnd() & 0x7FFFFFu);
    default: return sign | ((rnd() % 256u) << 23) | (rnd() & 0x7FFFFFu);
    }
}

static void fill_matrix(RwMatrix *m, int wild)
{
    uint32_t *w = (uint32_t *)m;
    int i;

    for (i = 0; i < 16; i++)
        w[i] = (i % 4 == 3) ? rnd() : rnd_float_bits(wild);
}

static void fill_regs(void)
{
    uint32_t *w = (uint32_t *)&p4pc_vu0;
    size_t i;

    for (i = 0; i < sizeof p4pc_vu0 / 4; i++)
        w[i] = rnd();
    p4pc_vu0.vf[0].f[0] = 0.0f;
    p4pc_vu0.vf[0].f[1] = 0.0f;
    p4pc_vu0.vf[0].f[2] = 0.0f;
    p4pc_vu0.vf[0].f[3] = 1.0f;
}

/* what: 0 product, 1 slot, 2 point, 3 vector, 4 points, 5 vectors; the lanes the variant does not write */
static unsigned dropped(int reg, int what)
{
    switch (what) {
    case 0:
    case 1:
        if (reg >= 1 && reg <= 9)
            return 15;
        if (reg == 13)
            return what == 1 ? 15 : 0;
        return reg == 32 ? 14 : 0;
    case 2:
        return (reg >= 1 && reg <= 5) ? 15 : reg == 32 ? 14 : 0;
    case 3:
        return (reg >= 1 && reg <= 4) ? 15 : reg == 32 ? 14 : 0;
    default:
        return (reg >= 1 && reg <= 6) ? 15 : reg == 32 ? 14 : 0;
    }
}

static int regs_differ(const P4Vu0State *x, const P4Vu0State *y, int what)
{
    int reg, lane, bad = 0;

    for (reg = 0; reg < 33; reg++) {
        const P4Vu0Reg *rx = reg == 32 ? &x->acc : &x->vf[reg];
        const P4Vu0Reg *ry = reg == 32 ? &y->acc : &y->vf[reg];

        for (lane = 0; lane < 4; lane++)
            if (!((dropped(reg, what) >> (3 - lane)) & 1u) && rx->u[lane] != ry->u[lane]) {
                if (getenv("RWC_VU0_TEST_VERBOSE"))
                    fprintf(stderr, "  reg %d lane %d: %08x vs %08x\n", reg, lane, rx->u[lane], ry->u[lane]);
                bad++;
            }
    }
    if (memcmp(&x->q, &y->q, sizeof x->q) != 0 || memcmp(x->vi, y->vi, sizeof x->vi) != 0)
        bad++;
    if (bad && getenv("RWC_VU0_TEST_VERBOSE"))
        fprintf(stderr, "  register differences in case what=%d: %d\n", what, bad);
    return bad;
}

int main(int argc, char **argv)
{
    long n = argc > 1 ? atol(argv[1]) : 200000, it, cases = 0, bad_cases = 0;
    unsigned csr = _mm_getcsr();

    _mm_setcsr(csr | 0xE040u | 0x1F80u); /* the EE float mode: round toward zero, flush to zero, denormals are zero */
    for (it = 0; it < n; it++) {
        int wild = (it % 4) == 3, what = (int)(rnd() % 6), bad = 0;

        _mm_setcsr((it % 16) == 5 ? csr : (csr | 0xE040u | 0x1F80u)); /* some cases outside the EE float mode: both providers take the exact emulation */
        RwMatrix a, b, d0, dp, dl;
        P4Vu0State regs, rp, rl;
        RwV3d in[40], op[40], ol[40];
        RwInt32 count = (RwInt32)(rnd() % 20) - 1;
        int alias = (int)(rnd() % 3), k;

        fill_matrix(&a, wild);
        fill_matrix(&b, wild);
        fill_matrix(&d0, 0);
        fill_regs();
        regs = p4pc_vu0;
        for (k = 0; k < 40; k++) {
            uint32_t *w = (uint32_t *)&in[k];

            w[0] = rnd_float_bits(wild);
            w[1] = rnd_float_bits(wild);
            w[2] = rnd_float_bits(wild);
        }
        memset(op, 0x5A, sizeof op);
        memset(ol, 0x5A, sizeof ol);
        if (what <= 1) {
            RwMatrix pa = a, pb = b, la = a, lb = b;
            const RwMatrix *spa = alias == 1 ? &dp : &pa, *spb = alias == 2 ? &dp : &pb;
            const RwMatrix *sla = alias == 1 ? &dl : &la, *slb = alias == 2 ? &dl : &lb;

            dp = alias == 1 ? a : alias == 2 ? b : d0;
            dl = dp;
            p4pc_vu0 = regs;
            (what ? pin_rwcVu0MatrixMultiply : pin_rwcVu0MatrixProduct)(&dp, spa, spb);
            rp = p4pc_vu0;
            p4pc_vu0 = regs;
            (what ? rwcVu0MatrixMultiply : rwcVu0MatrixProduct)(&dl, sla, slb);
            rl = p4pc_vu0;
            (void)pa; (void)pb; (void)la; (void)lb;
            bad += memcmp(&dp, &dl, sizeof dp) != 0;
        } else {
            int cnt = (what <= 3) ? 1 : (count < 0 ? 0 : count);
            int overlap = (what >= 4 && (rnd() % 4) == 0 && cnt > 1);
            RwV3d pbuf[40], lbuf[40];

            memcpy(pbuf, in, sizeof pbuf);
            memcpy(lbuf, pbuf, sizeof pbuf);
            p4pc_vu0 = regs;
            if (what == 2)
                pin_rwcVu0TransformPoint(&op[0], &in[0], &a);
            else if (what == 3)
                pin_rwcVu0TransformVector(&op[0], &in[0], &a);
            else if (what == 4)
                pin_rwcVu0TransformPoints(overlap ? pbuf + 1 : op, pbuf, cnt, &a);
            else
                pin_rwcVu0TransformVectors(overlap ? pbuf + 1 : op, pbuf, cnt, &a);
            rp = p4pc_vu0;
            p4pc_vu0 = regs;
            if (what == 2)
                rwcVu0TransformPoint(&ol[0], &in[0], &a);
            else if (what == 3)
                rwcVu0TransformVector(&ol[0], &in[0], &a);
            else if (what == 4)
                rwcVu0TransformPoints(overlap ? lbuf + 1 : ol, lbuf, cnt, &a);
            else
                rwcVu0TransformVectors(overlap ? lbuf + 1 : ol, lbuf, cnt, &a);
            rl = p4pc_vu0;
            if (what >= 4 && overlap)
                bad += memcmp(pbuf, lbuf, sizeof pbuf) != 0;
            else
                bad += memcmp(op, ol, sizeof op) != 0;
            if (bad && getenv("RWC_VU0_TEST_VERBOSE")) {
                const uint32_t *x = (const uint32_t *)(overlap ? pbuf : op), *y = (const uint32_t *)(overlap ? lbuf : ol);
                int j;

                fprintf(stderr, "  what %d cnt %d overlap %d\\n", what, cnt, overlap);
                for (j = 0; j < (int)(sizeof pbuf / 4); j++)
                    if (x[j] != y[j])
                        fprintf(stderr, "    word %d: pin %08x lean %08x\\n", j, x[j], y[j]);
            }
        }
        bad += regs_differ(&rp, &rl, what);
        cases++;
        if (bad) {
            if (++bad_cases <= 5)
                fprintf(stderr, "mismatch: iteration %ld what %d alias %d count %d wild %d (%d items)\n", it, what, alias, (int)count, wild, bad);
        }
    }
    _mm_setcsr(csr);
    printf("rwc_vu0 variant test: %ld cases, %ld mismatches\n", cases, bad_cases);
    return bad_cases != 0;
}
