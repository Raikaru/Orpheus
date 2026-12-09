/* The EE adder's inline sequence (tools/ee_float_cc.py, mode addhw; docs/porting.md "Add and subtract inline") against the guard-bit integer adder
 * (p4pc_ee_add_bits, include/p4pc/eefloat.h), on hundreds of millions of operand pairs, in the EE float mode. The adds under test are the launcher's own code:
 * tools/p3/tests/ee_add_inline_unit.c is compiled through it. The operand generators are those of tests/ee_float_test.c (Izanagi's tests: every exponent pair with eleven
 * mantissa patterns and the four sign combinations, six kinds of random operands, near-cancelling pairs), plus the pairs the sign test in front of the masked add
 * separates (equal signs / opposite signs at every exponent distance, exponent 255 on either side, zero and denormal operands).
 *
 *     ee_add_inline_test [SCALE]       SCALE multiplies the random part (default 1: 216 million pairs per operation, about 10 s on a 3 GHz core)
 * Exit 0 = every result equal, 1 = a difference (the first twelve are printed), 77 = no EE float mode on this target. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "p4pc/eefloat.h"
#include "p4pc/hostmath.h"

float ee_t_add(float a, float b);
float ee_t_sub(float a, float b);
float ee_t_add_lit(float a);
float ee_t_lit_sub(float a);
float ee_t_sub_lit(float a);
float ee_t_add_zero(float a);
float ee_t_sub_zero(float a);
float ee_t_add_negzero(float a);
float ee_t_one_minus(float a);
float ee_t_dbl(float a);
float ee_t_cancel(float a);
float ee_t_madd(float a, float b, float c);
float ee_t_msub(float a, float b, float c);
float ee_t_chain(float a, float b, float c, float d);
void ee_t_loop(float *o, const float *a, const float *b, int n);

static uint64_t rng = 0x9E3779B97F4A7C15ull;

static uint32_t next32(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (uint32_t)(rng >> 16);
}

static uint32_t bits(float f)
{
    uint32_t u;

    memcpy(&u, &f, sizeof u);
    return u;
}

static float flt(uint32_t u)
{
    float f;

    memcpy(&f, &u, sizeof f);
    return f;
}

static unsigned long fails;
static unsigned long checked;

static void check(const char *what, uint32_t a, uint32_t b, uint32_t got, uint32_t want)
{
    checked++;
    if (got != want) {
        if (fails < 12) {
            fprintf(stderr, "ee_add_inline_test: %s(%08x, %08x) = %08x, expected %08x\n", what, (unsigned)a, (unsigned)b, (unsigned)got, (unsigned)want);
        }
        fails++;
    }
}

static uint32_t operand(int kind)
{
    static const uint32_t edge[] = {0x00000000u, 0x80000000u, 0x00000001u, 0x007FFFFFu, 0x00800000u, 0x80800000u, 0x3F800000u, 0xBF800000u, 0x40000000u,
                                    0x7F7FFFFFu, 0xFF7FFFFFu, 0x7F800000u, 0x7FFFFFFFu, 0xFFFFFFFFu, 0x7E800000u, 0x01000000u, 0x7F000000u, 0x3F7FFFFFu};
    const uint32_t r = next32();

    switch (kind) {
    case 0:
        return r;                                                     /* any pattern */
    case 1:
        return (r & 0x807FFFFFu) | ((100u + next32() % 56u) << 23);    /* the range games use */
    case 2:
        return (r & 0x807FFFFFu) | ((next32() % 5u) << 23);           /* near the bottom of the range */
    case 3:
        return (r & 0x807FFFFFu) | ((250u + next32() % 6u) << 23);    /* near the top */
    default:
        return edge[r % (sizeof edge / sizeof edge[0])];
    }
}

static uint32_t sparse_operand(void)
{
    const uint32_t r = next32();
    const uint32_t m = (r & 1u) ? 0u : (next32() & next32() & 0x7FFFFFu);

    return (r & 0x80000000u) | ((next32() % 256u) << 23) | m;
}

static void check_pair(uint32_t a, uint32_t b)
{
    check("add", a, b, bits(ee_t_add(flt(a), flt(b))), p4pc_ee_add_bits(a, b));
    check("sub", a, b, bits(ee_t_sub(flt(a), flt(b))), p4pc_ee_sub_bits(a, b));
}

/* the variants (a literal operand, one operand twice, the madd / msub and chain shapes, the loop): fewer pairs, the same references */
static uint32_t ref_mul(uint32_t a, uint32_t b)
{
    /* the EE multiplies with truncation: the exact product, truncated, flushed; computed as the host does it in the EE mode (the test is of the adds) */
    const volatile float x = flt(a);
    const volatile float y = flt(b);

    return bits(x * y);
}

static void check_variants(uint32_t a, uint32_t b, uint32_t c)
{
    uint32_t m;
    uint32_t r;

    check("add_lit", a, 0x3FC00000u, bits(ee_t_add_lit(flt(a))), p4pc_ee_add_bits(a, 0x3FC00000u));
    check("lit_sub", 0x3DCCCCCDu, a, bits(ee_t_lit_sub(flt(a))), p4pc_ee_sub_bits(0x3DCCCCCDu, a));
    check("sub_lit", a, bits(3.0e10f), bits(ee_t_sub_lit(flt(a))), p4pc_ee_sub_bits(a, bits(3.0e10f)));
    check("add_zero", a, 0, bits(ee_t_add_zero(flt(a))), p4pc_ee_add_bits(a, 0u));
    check("sub_zero", a, 0, bits(ee_t_sub_zero(flt(a))), p4pc_ee_sub_bits(a, 0u));
    check("add_negzero", a, 0x80000000u, bits(ee_t_add_negzero(flt(a))), p4pc_ee_add_bits(a, 0x80000000u));
    check("one_minus", 0x3F800000u, a, bits(ee_t_one_minus(flt(a))), p4pc_ee_sub_bits(0x3F800000u, a));
    check("dbl", a, a, bits(ee_t_dbl(flt(a))), p4pc_ee_add_bits(a, a));
    check("cancel", a, a, bits(ee_t_cancel(flt(a))), p4pc_ee_sub_bits(a, a));
    m = ref_mul(a, b);
    check("madd", a, b, bits(ee_t_madd(flt(a), flt(b), flt(c))), p4pc_ee_add_bits(c, m));
    check("msub", a, b, bits(ee_t_msub(flt(a), flt(b), flt(c))), p4pc_ee_sub_bits(c, m));
    r = p4pc_ee_add_bits(a, b);
    r = p4pc_ee_sub_bits(r, c);
    r = p4pc_ee_add_bits(r, a ^ c);
    check("chain", a, b, bits(ee_t_chain(flt(a), flt(b), flt(c), flt(a ^ c))), r);
}

static void check_loop(void)
{
    float a[16];
    float b[16];
    float o[16];
    int i;
    int n;

    for (n = 1; n <= 16; n++) {
        for (i = 0; i < 16; i++) {
            a[i] = flt(operand(1));
            b[i] = flt(operand(i % 5));
        }
        ee_t_loop(o, a, b, n);
        for (i = 0; i < n; i++) {
            check("loop", bits(a[i]), bits(b[i]), bits(o[i]), p4pc_ee_sub_bits(p4pc_ee_add_bits(bits(a[i]), bits(b[i])), bits(a[n - 1 - i])));
        }
    }
}

static void exhaustive(void)
{
    static const uint32_t mant[] = {0u, 1u, 2u, 0x7FFFFFu, 0x7FFFFEu, 0x400000u, 0x3FFFFFu, 0x155555u, 0x2AAAAAu, 0x000100u, 0x7FF000u};
    unsigned ea;
    unsigned eb;
    unsigned ma;
    unsigned mb;

    for (ea = 0; ea < 256; ea++) {
        for (eb = 0; eb < 256; eb++) {
            for (ma = 0; ma < sizeof mant / sizeof mant[0]; ma++) {
                for (mb = 0; mb < sizeof mant / sizeof mant[0]; mb++) {
                    const uint32_t a = (ea << 23) | mant[ma];
                    const uint32_t b = (eb << 23) | mant[mb];

                    check_pair(a, b);
                    check_pair(a | 0x80000000u, b);
                    check_pair(a, b | 0x80000000u);
                    check_pair(a | 0x80000000u, b | 0x80000000u);
                }
            }
        }
    }
}

/* every exponent distance with the mantissa patterns that make the dropped bits matter, both orders and all sign pairs, then random mantissas */
static void distances(unsigned long per)
{
    unsigned ea;
    unsigned d;
    unsigned long i;

    for (ea = 1; ea < 255; ea++) {
        for (d = 0; d < 40; d++) {
            for (i = 0; i < per; i++) {
                const uint32_t ma = next32() & 0x7FFFFFu;
                const uint32_t mb = (i & 1u) ? 0x7FFFFFu : (next32() & 0x7FFFFFu);
                const unsigned eb = ea >= d ? ea - d : 0u;
                const unsigned eb2 = ea + d < 256u ? ea + d : 255u;
                const uint32_t s = next32() & 0x80000000u;
                const uint32_t t = next32() & 0x80000000u;

                check_pair(s | (ea << 23) | ma, t | (eb << 23) | mb);
                check_pair(s | (ea << 23) | ma, t | (eb2 << 23) | mb);
                check_pair(t | (eb << 23) | mb, s | (ea << 23) | ma);
            }
        }
    }
}

int main(int argc, char **argv)
{
    const unsigned long scale = argc > 1 ? strtoul(argv[1], NULL, 10) : 1ul;
    unsigned long i;
    int kind;
    int kb;

#if defined(__arm__) && !defined(__SSE2__)
    /* 32-bit ARM with VFP: hostmath.h has no mode for it yet (the sequence is prepared, tools/ee_float_cc.py ADDHW_TARGETS); the test sets FPSCR itself: RMode = round
     * toward zero (bits 23:22), FZ = flush to zero (bit 24) */
    {
        unsigned fpscr;

        __asm__ volatile("vmrs %0, fpscr" : "=r"(fpscr));
        fpscr |= (3u << 22) | (1u << 24);
        __asm__ volatile("vmsr fpscr, %0" : : "r"(fpscr));
    }
#else
    if (!p4pc_fpu_ee_mode()) {
        fprintf(stderr, "ee_add_inline_test: no EE float mode on this target\n");
        return 77;
    }
#endif
    exhaustive();
    distances(40ul * scale);
    for (kind = 0; kind < 6; kind++) {
        for (kb = 0; kb < 6; kb++) {
            for (i = 0; i < 1500000ul * scale; i++) {
                const uint32_t a = kind == 5 ? sparse_operand() : operand(kind);
                const uint32_t b = kb == 5 ? sparse_operand() : operand(kb);

                check_pair(a, b);
                check_pair(a, a ^ (next32() & 0x807FFFFFu & (0u - (next32() & 1u))));   /* nearly equal magnitudes: cancellation */
                if ((i & 7u) == 0u) {
                    check_variants(a, b, operand(kb));
                }
            }
        }
    }
    check_loop();
    for (i = 0; i < 20000ul * scale; i++) {
        check_loop();
    }
    if (fails != 0) {
        fprintf(stderr, "ee_add_inline_test: FAIL, %lu of %lu differ\n", fails, checked);
        return 1;
    }
    printf("ee_add_inline_test: ok (%lu results)\n", checked);
    return 0;
}
