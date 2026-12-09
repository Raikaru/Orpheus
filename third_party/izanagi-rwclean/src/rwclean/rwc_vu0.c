/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the PlayStation 2 driver's matrix and vector transform providers (docs/rw_clean.md, phase 1).
 *
 * At engine start the retail driver installs VU0 routines in the engine's matrix-multiply and vector-transform slots
 * (retail 0x00402390..0x00402570); the GL device installs these (src/render/p4gl_device.c). They compute in VU0 macro
 * arithmetic (rwc.h: rwcVuMul/rwcVuMadd): each output lane is the accumulated sum right * x, + up * y, + at * z, then
 * + pos * 1 for a point, one truncation per step. A matrix product is that transform of each of the left matrix's rows,
 * stored as whole register quadwords: the destination's padding words get the w words vf10-vf12 already held, and the
 * provider keeps the destination's flags word (RwMatrixMultiply writes its own).
 *
 * VU0 registers are state the game sees: code that runs after these routines stores lanes it did not set, so each routine
 * leaves the port's VU0 register file (p4pc_vu0, include/p4pc/vu0.h) as retail's does (recorded in the interpreter):
 * - matrix product: vf1-vf4 the left matrix's rows and vf5-vf8 the right's (all four words), vf9-vf12 the result rows
 *   (x, y, z; w kept, and stored with the rows), ACC the position row's sum before the right matrix's position is added
 *   (x, y, z; w kept); the provider also loads the destination's first row into vf13 and keeps its flags word in vf9.w;
 * - transforms: vf1-vf4 (vf1-vf3 for vectors) the matrix rows; a single point or vector computes in vf5 (vf4) loaded
 *   with the input and w = 0, ACC the sum before the last term; the array forms leave the last result in vf6 (x, y, z)
 *   and in vf5 the vector after the last one (x, y, z, w = 0), which they load ahead. */
#include "rwc.h"
#include "p4pc/vu0.h"

/* A matrix row with the word after it (flags or padding), as the VU's quadword load reads it. */
static void rwcVuLoadRow(int reg, const RwV3d *row)
{
    const RwUInt32 *w = (const RwUInt32 *)row;

    p4pc_vu0.vf[reg].u[0] = w[0];
    p4pc_vu0.vf[reg].u[1] = w[1];
    p4pc_vu0.vf[reg].u[2] = w[2];
    p4pc_vu0.vf[reg].u[3] = w[3];
}

static void rwcVuLoadVector(int reg, const RwV3d *v)
{
    const RwUInt32 *w = (const RwUInt32 *)v;

    p4pc_vu0.vf[reg].u[0] = w[0];
    p4pc_vu0.vf[reg].u[1] = w[1];
    p4pc_vu0.vf[reg].u[2] = w[2];
    p4pc_vu0.vf[reg].u[3] = 0;
}

static void rwcVuSetXyz(P4Vu0Reg *reg, RwReal x, RwReal y, RwReal z)
{
    reg->u[0] = rwcBits(x);
    reg->u[1] = rwcBits(y);
    reg->u[2] = rwcBits(z);
}

/* One input through m: out = (right * x + up * y + at * z) [+ pos], acc = the sum before its last term. This is the exact emulation, one double-precision
 * operation per VU0 operation with the operand rules and the clamps of rwc.h; rwcVuTransform below takes the same result from the host's own instructions
 * whenever that is provably identical. */
static __attribute__((noinline)) void rwcVuTransformSlow(RwV3d *out, RwV3d *acc, RwReal x, RwReal y, RwReal z, const RwMatrix *m, int point)
{
    RwV3d s;

    s.x = rwcVuMadd(rwcVuMul(m->right.x, x), m->up.x, y);
    s.y = rwcVuMadd(rwcVuMul(m->right.y, x), m->up.y, y);
    s.z = rwcVuMadd(rwcVuMul(m->right.z, x), m->up.z, y);
    if (point) {
        s.x = rwcVuMadd(s.x, m->at.x, z);
        s.y = rwcVuMadd(s.y, m->at.y, z);
        s.z = rwcVuMadd(s.z, m->at.z, z);
        out->x = rwcVuMadd(s.x, m->pos.x, 1.0f);
        out->y = rwcVuMadd(s.y, m->pos.y, 1.0f);
        out->z = rwcVuMadd(s.z, m->pos.z, 1.0f);
    } else {
        out->x = rwcVuMadd(s.x, m->at.x, z);
        out->y = rwcVuMadd(s.y, m->at.y, z);
        out->z = rwcVuMadd(s.z, m->at.z, z);
    }
    *acc = s;
}

/* The native route. With the thread in the EE float mode (round toward zero, denormals and their results flushed to zero: the host's own mode for game
 * code, include/p4pc/hostmath.h) a float multiply is the exact product truncated, and a float add is the exact sum truncated: the very values the double-precision
 * operations above reach through rwcVuMul and rwcVuMadd (a double holds a float product exactly; truncating the double sum to double and then to float is
 * truncating the exact sum to float; the flush of a result below the smallest normal float is the converting instruction's own, so the clamps of p4_vu0_fixup
 * never fire). What the host cannot do is read an operand with an all-ones exponent as the largest float: the route is taken only when no operand has one.
 * Lanes go through vector instructions on purpose: the mirror's EE float rewrite turns every scalar float add into the EE FPU's guard-bit adder, which is
 * not the VU0's, and leaves vector arithmetic alone. (tests/rwc_vu0_fast_test.c compares both routes bit for bit.) */
typedef float RwcVuV4 __attribute__((vector_size(16), aligned(4), may_alias));

/* The thread's float mode is the EE's: round toward zero, flush to zero, denormals are zero. */
static inline int rwcVuNativeMode(void)
{
#if defined(__SSE2__)
    return (__builtin_ia32_stmxcsr() & 0xE040u) == 0xE040u;
#elif defined(__aarch64__)
    unsigned long fpcr;

    __asm__ volatile("mrs %0, fpcr" : "=r"(fpcr));
    return (fpcr & ((3ul << 22) | (1ul << 24))) == ((3ul << 22) | (1ul << 24));
#else
    return 0;
#endif
}

/* Bit 31 of the result is set when v has an all-ones exponent (infinity or NaN), clear for every other float. */
static inline RwUInt32 rwcVuMaxExp(RwReal v)
{
    return (rwcBits(v) & 0x7F800000u) + 0x00800000u;
}

/* 1 when m can go through the native route: the EE mode and no entry with an all-ones exponent. */
static inline int rwcVuNativeMatrix(const RwMatrix *m)
{
    const RwUInt32 f = rwcVuMaxExp(m->right.x) | rwcVuMaxExp(m->right.y) | rwcVuMaxExp(m->right.z) | rwcVuMaxExp(m->up.x) | rwcVuMaxExp(m->up.y) | rwcVuMaxExp(m->up.z) |
                       rwcVuMaxExp(m->at.x) | rwcVuMaxExp(m->at.y) | rwcVuMaxExp(m->at.z) | rwcVuMaxExp(m->pos.x) | rwcVuMaxExp(m->pos.y) | rwcVuMaxExp(m->pos.z);

    return (f & 0x80000000u) == 0 && rwcVuNativeMode();
}

/* rwcVuTransformSlow's result; native is rwcVuNativeMatrix(m), checked by the caller once for many inputs. */
static inline __attribute__((always_inline)) void rwcVuTransform(RwV3d *out, RwV3d *acc, RwReal x, RwReal y, RwReal z, const RwMatrix *m, int point, int native)
{
    if (native && ((rwcVuMaxExp(x) | rwcVuMaxExp(y) | rwcVuMaxExp(z)) & 0x80000000u) == 0) {
        /* The matrix may sit at any 4-byte aligned address (a local of the game's code that the callers laid out as plain floats): launder the pointer so that the compiler,
         * which takes an RwMatrix to be 16-byte aligned, does not fold these loads into aligned vector memory operands. */
        const char *mp = (const char *)m;
        RwcVuV4 right, up, at, pos;

        __asm__("" : "+r"(mp));
        right = *(const RwcVuV4 *)(const void *)(mp + __builtin_offsetof(RwMatrix, right));
        up = *(const RwcVuV4 *)(const void *)(mp + __builtin_offsetof(RwMatrix, up));
        at = *(const RwcVuV4 *)(const void *)(mp + __builtin_offsetof(RwMatrix, at));
        pos = *(const RwcVuV4 *)(const void *)(mp + __builtin_offsetof(RwMatrix, pos));
        const RwcVuV4 vx = {x, x, x, x}, vy = {y, y, y, y}, vz = {z, z, z, z};
        RwcVuV4 s = right * vx + up * vy;
        RwcVuV4 r;

        if (point) {
            s = s + at * vz;
            r = s + pos;
        } else {
            r = s + at * vz;
        }
        acc->x = s[0];
        acc->y = s[1];
        acc->z = s[2];
        out->x = r[0];
        out->y = r[1];
        out->z = r[2];
        return;
    }
    rwcVuTransformSlow(out, acc, x, y, z, m, point);
}

/* dst = a * b with its register effects; the caller writes dst's flags and decides vf13/vf9.w. */
void rwcVu0MatrixProduct(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b)
{
    RwMatrix ra = *a, rb = *b;
    RwV3d r[4], acc;
    const int native = rwcVuNativeMatrix(b); /* b's words are rb's: dst is written only below */
    int i;

    rwcVuLoadRow(1, &ra.right); rwcVuLoadRow(2, &ra.up); rwcVuLoadRow(3, &ra.at); rwcVuLoadRow(4, &ra.pos);
    rwcVuLoadRow(5, &rb.right); rwcVuLoadRow(6, &rb.up); rwcVuLoadRow(7, &rb.at); rwcVuLoadRow(8, &rb.pos);
    rwcVuTransform(&r[0], &acc, ra.right.x, ra.right.y, ra.right.z, &rb, 0, native);
    rwcVuTransform(&r[1], &acc, ra.up.x, ra.up.y, ra.up.z, &rb, 0, native);
    rwcVuTransform(&r[2], &acc, ra.at.x, ra.at.y, ra.at.z, &rb, 0, native);
    rwcVuTransform(&r[3], &acc, ra.pos.x, ra.pos.y, ra.pos.z, &rb, 1, native);
    for (i = 0; i < 4; i++)
        rwcVuSetXyz(&p4pc_vu0.vf[9 + i], r[i].x, r[i].y, r[i].z);
    rwcVuSetXyz(&p4pc_vu0.acc, acc.x, acc.y, acc.z);
    dst->right = r[0];
    dst->up = r[1];
    dst->pad1 = p4pc_vu0.vf[10].u[3];
    dst->at = r[2];
    dst->pad2 = p4pc_vu0.vf[11].u[3];
    dst->pos = r[3];
    dst->pad3 = p4pc_vu0.vf[12].u[3];
}

/* dst = a * b: each row of a transformed by b, the position row as a point. */
// FUN_00402390
void rwcVu0MatrixMultiply(RwMatrix *dst, const RwMatrix *a, const RwMatrix *b)
{
    rwcVuLoadRow(13, &dst->right);
    rwcVu0MatrixProduct(dst, a, b);
    p4pc_vu0.vf[9].u[3] = p4pc_vu0.vf[13].u[3];
}

static void rwcVuTransformOne(RwV3d *out, const RwV3d *in, const RwMatrix *m, int point)
{
    int reg = point ? 5 : 4;
    RwV3d r, acc;

    rwcVuLoadRow(1, &m->right); rwcVuLoadRow(2, &m->up); rwcVuLoadRow(3, &m->at);
    if (point)
        rwcVuLoadRow(4, &m->pos);
    rwcVuLoadVector(reg, in);
    rwcVuTransform(&r, &acc, p4pc_vu0.vf[reg].f[0], p4pc_vu0.vf[reg].f[1], p4pc_vu0.vf[reg].f[2], m, point, rwcVuNativeMatrix(m));
    rwcVuSetXyz(&p4pc_vu0.vf[reg], r.x, r.y, r.z);
    rwcVuSetXyz(&p4pc_vu0.acc, acc.x, acc.y, acc.z);
    *out = r;
}

static void rwcVuTransformMany(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m, int point)
{
    RwInt32 i;
    RwV3d r, acc;
    const int native = rwcVuNativeMatrix(m);

    rwcVuLoadRow(1, &m->right); rwcVuLoadRow(2, &m->up); rwcVuLoadRow(3, &m->at);
    if (point)
        rwcVuLoadRow(4, &m->pos);
    rwcVuLoadVector(5, &in[0]);
    for (i = 0; i < count; i++) {
        RwReal x = p4pc_vu0.vf[5].f[0], y = p4pc_vu0.vf[5].f[1], z = p4pc_vu0.vf[5].f[2];

        rwcVuLoadVector(5, &in[i + 1]);
        rwcVuTransform(&r, &acc, x, y, z, m, point, native);
        rwcVuSetXyz(&p4pc_vu0.vf[6], r.x, r.y, r.z);
        rwcVuSetXyz(&p4pc_vu0.acc, acc.x, acc.y, acc.z);
        out[i] = r;
    }
}

// FUN_00402410
RwV3d *rwcVu0TransformPoint(RwV3d *out, const RwV3d *in, const RwMatrix *m)
{
    rwcVuTransformOne(out, in, m, 1);
    return out;
}

// FUN_00402470
RwV3d *rwcVu0TransformPoints(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m)
{
    rwcVuTransformMany(out, in, count, m, 1);
    return out;
}

// FUN_00402510
RwV3d *rwcVu0TransformVector(RwV3d *out, const RwV3d *in, const RwMatrix *m)
{
    rwcVuTransformOne(out, in, m, 0);
    return out;
}

// FUN_00402570
RwV3d *rwcVu0TransformVectors(RwV3d *out, const RwV3d *in, RwInt32 count, const RwMatrix *m)
{
    rwcVuTransformMany(out, in, count, m, 0);
    return out;
}
