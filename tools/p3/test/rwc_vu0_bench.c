/* SPDX-License-Identifier: MIT */
/* The cost of the clean layer's VU0 providers, per call, in instructions (docs/p3/OVERHEAD-PLAN.md section 6 row 8): a loop that calls one provider N times on 64 normal matrices, linked
 * against the pin's rwc_vu0.c or the port's variant (config/rwclean/port/rwc_vu0.c) and run under `perf stat -e instructions:u`; (instructions(N) - instructions(0)) / N is the cost of a call.
 * Build and run as the header of rwc_vu0_variant_test.c does (-m32 -static for a Linux i386 count), then
 *   perf stat -x, -e instructions:u ./bench product 1000000 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <emmintrin.h>

#include "rwc.h"
#include "p4pc/vu0.h"

P4Vu0State p4pc_vu0;

void rwcVu0MatrixProduct(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b);
RwV3d *rwcVu0TransformPoint(RwV3d *out, const RwV3d *in, const RwMatrix *m);
RwV3d *rwcVu0TransformPoints(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m);
RwV3d *rwcVu0TransformVector(RwV3d *out, const RwV3d *in, const RwMatrix *m);

static uint32_t rng = 12345u;
static uint32_t rnd(void)
{
    rng = rng * 1664525u + 1013904223u;
    return rng >> 8;
}

static float rf(void)
{
    uint32_t b = ((rnd() & 1u) << 31) | ((120u + rnd() % 12u) << 23) | (rnd() & 0x7FFFFFu);
    float f;

    memcpy(&f, &b, 4);
    return f;
}

int main(int argc, char **argv)
{
    static RwMatrix a[64], b[64];
    static RwV3d pts[64][17], out[17];
    RwMatrix dst;
    long n = argc > 2 ? atol(argv[2]) : 1000000, i;
    int mode = argc > 1 && !strcmp(argv[1], "point") ? 1 : argc > 1 && !strcmp(argv[1], "vector") ? 2 : argc > 1 && !strcmp(argv[1], "points16") ? 3 : 0;
    uint32_t sink = 0;
    int j, k;

    _mm_setcsr(_mm_getcsr() | 0xE040u | 0x1F80u);
    for (j = 0; j < 64; j++) {
        float *fa = (float *)&a[j], *fb = (float *)&b[j];

        for (k = 0; k < 16; k++) {
            fa[k] = rf();
            fb[k] = rf();
        }
        for (k = 0; k < 17; k++) {
            pts[j][k].x = rf();
            pts[j][k].y = rf();
            pts[j][k].z = rf();
        }
    }
    memset(&dst, 0, sizeof dst);
    for (i = 0; i < n; i++) {
        const RwMatrix *pa = &a[i & 63], *pb = &b[(i * 7) & 63];

        switch (mode) {
        case 0:
            rwcVu0MatrixProduct(&dst, pa, pb);
            sink ^= ((uint32_t *)&dst)[i & 15];
            break;
        case 1:
            rwcVu0TransformPoint(&out[0], &pts[i & 63][0], pb);
            sink ^= ((uint32_t *)&out[0])[i % 3];
            break;
        case 2:
            rwcVu0TransformVector(&out[0], &pts[i & 63][0], pb);
            sink ^= ((uint32_t *)&out[0])[i % 3];
            break;
        default:
            rwcVu0TransformPoints(out, pts[i & 63], 16, pb);
            sink ^= ((uint32_t *)&out[15])[i % 3];
            break;
        }
    }
    printf("%u\n", sink);
    return 0;
}
