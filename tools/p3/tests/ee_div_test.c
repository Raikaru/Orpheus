/* p4pc_ee_div (src/platform/ee_float.c: the x87 fast path on i386 / x86-64, the integer divider elsewhere) against the two definitions it must equal, bit for bit:
 * p4pc_ee_div_bits (the x87 formulation with its clamps) and p4pc_ee_div_bits_int (integers, correctly rounded to nearest, ties to even; include/p4pc/eefloat.h). Operands: random
 * bit patterns, the range games use, near the bottom and the top of the exponent range, the edge values, and pairs chosen so that the quotient lands at the edges of the float
 * range (the exponent of the quotient from -3 to 4 and from 251 to 258: flushed, denormal, normal, overflowing, clamped).
 *     ee_div_test [SCALE]      SCALE multiplies the random part (default 1: 200 million pairs, two results each, plus the 14 million at the edges of the range)
 * Exit 0 = all equal, 1 = a difference (the first twelve are printed), 77 = no EE float mode on this target. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "p4pc/eefloat.h"
#include "p4pc/hostmath.h"

static uint64_t rng = 0xD1B54A32D192ED03ull;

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
            fprintf(stderr, "ee_div_test: %s(%08x, %08x) = %08x, expected %08x\n", what, (unsigned)a, (unsigned)b, (unsigned)got, (unsigned)want);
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
        return r;
    case 1:
        return (r & 0x807FFFFFu) | ((100u + next32() % 56u) << 23);
    case 2:
        return (r & 0x807FFFFFu) | ((next32() % 5u) << 23);
    case 3:
        return (r & 0x807FFFFFu) | ((250u + next32() % 6u) << 23);
    default:
        return edge[r % (sizeof edge / sizeof edge[0])];
    }
}

static void check_pair(uint32_t a, uint32_t b)
{
    const uint32_t want = p4pc_ee_div_bits(a, b);

    check("div", a, b, bits(p4pc_ee_div(flt(a), flt(b))), want);
    check("div(int)", a, b, p4pc_ee_div_bits_int(a, b), want);
}

int main(int argc, char **argv)
{
    const unsigned long scale = argc > 1 ? strtoul(argv[1], NULL, 10) : 1ul;
    unsigned long i;
    int kind;
    int kb;
    int de;
    unsigned ea;

    if (!p4pc_fpu_ee_mode()) {
        fprintf(stderr, "ee_div_test: no EE float mode on this target\n");
        return 77;
    }
    for (kind = 0; kind < 5; kind++) {
        for (kb = 0; kb < 5; kb++) {
            for (i = 0; i < 4000000ul * scale; i++) {
                check_pair(operand(kind), operand(kb));
            }
        }
    }
    /* the quotient's exponent at the edges of the range, random mantissas and signs; mantissas of all ones and zero among them */
    for (ea = 1; ea < 255; ea++) {
        for (de = -4; de <= 6; de++) {
            const int eb = (int)ea - de;   /* the quotient's exponent field is de + 127, give or take one with the mantissas */
            int pass;

            if (eb < 1 || eb > 254) {
                continue;
            }
            for (pass = 0; pass < 12; pass++) {
                for (i = 0; i < 2000ul * scale; i++) {
                    const uint32_t ma = pass == 0 ? 0u : pass == 1 ? 0x7FFFFFu : (next32() & 0x7FFFFFu);
                    const uint32_t mb = pass == 2 ? 0u : pass == 3 ? 0x7FFFFFu : (next32() & 0x7FFFFFu);

                    check_pair((next32() & 0x80000000u) | (ea << 23) | ma, (next32() & 0x80000000u) | ((unsigned)eb << 23) | mb);
                }
            }
        }
    }
    if (fails != 0) {
        fprintf(stderr, "ee_div_test: FAIL, %lu of %lu differ\n", fails, checked);
        return 1;
    }
    printf("ee_div_test: ok (%lu results)\n", checked);
    return 0;
}
