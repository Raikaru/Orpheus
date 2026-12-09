/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADX_GetCoefficient (retail 0x00539858, subsystem "dec", nadx.h): the two predictor coefficients of an ADX file in Q12, from the
 * low-pass cutoff stored in its header and its sampling rate.
 *
 * Retail computes this in single precision with the EE's arithmetic and its own libm cos (func_0052e6d8, translated in ee_libm.c: the host cosf
 * differs in the last place for 18 of 20000 pairs), with 2*pi as the single 0x40c90fda (6.2831855f, 0x40c90fdb, differs for 1 pair in 20000).
 * This file is compiled through the EE float launcher (cmake/p3/100-port.cmake, p3portee), so the adds, subtracts, divides and square roots
 * are the EE's. With a = sqrt(2) - cos(2 pi cutoff / sfreq) and k = sqrt(2) - 1:
 *     b = (a - sqrt((a + k) * (a - k))) / k,   c1 = 2 b * 4096,   c2 = -b^2 * 4096
 * both truncated toward zero. The retail function leaves the second coefficient in $f0 as an integer bit pattern; the translation returns that
 * as a float and the native does too (nothing reads it). */
#include <math.h>
#include <stdint.h>
#include <string.h>


extern float p3n_retail_cosf(float x) __asm__("func_0052e6d8");

static int32_t trunc_w(float v)
{
    if (v >= 2147483648.0f)
        return 0x7fffffff;
    if (v <= -2147483648.0f)
        return (int32_t)0x80000000u;
    return (int32_t)v;
}

/* The two coefficients as the EE's cvt.w.s leaves them (32-bit); the stores narrow them to 16 bits. */
static void coefficients(int32_t cutoff, int32_t sfreq, int32_t *c1, int32_t *c2)
{
    float s2 = sqrtf(2.0f);
    float a = s2 - p3n_retail_cosf(((float)cutoff * 0x1.921fb4p+2f) / (float)sfreq);
    float k = s2 - 1.0f;
    float b = (a - sqrtf((a + k) * (a - k))) / k;

    *c1 = trunc_w((b + b) * 4096.0f);
    *c2 = trunc_w(-b * b * 4096.0f);
}

float func_00539858(int32_t cutoff, int32_t sfreq, void *c1, void *c2)
{
    int32_t n1, n2;
    float r;

    coefficients(cutoff, sfreq, &n1, &n2);
    *(int16_t *)c1 = (int16_t)n1;
    *(int16_t *)c2 = (int16_t)n2;
    memcpy(&r, &n2, sizeof r);
    return r;
}
