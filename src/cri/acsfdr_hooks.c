/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ACSFDR fader setters (retail 0x00531D40, 0x00531D48, 0x00531D58). Fader layout: see acs.c. */
#include <stdint.h>

#define HW32(p, off) (*(uint32_t *)((uint8_t *)(p) + (off)))

/* 0x00531D40: the fade curve byte (+0x18): 1 logarithmic, anything else power. */
void func_00531d40(uint8_t *f, int32_t curve)
{
    f[0x18] = (uint8_t)curve;
}

/* 0x00531D48: the fade-start hook: function +0x2c, argument +0x30, event +0x34 (func_005320b8 calls it). */
void func_00531d48(uint8_t *f, uint32_t fn, uint32_t obj, uint32_t ev)
{
    HW32(f, 0x34) = ev;
    HW32(f, 0x2c) = fn;
    HW32(f, 0x30) = obj;
}

/* 0x00531D58: the fade-end hook: function +0x38, argument +0x3c, event +0x40 (func_005320e8 calls it). */
void func_00531d58(uint8_t *f, uint32_t fn, uint32_t obj, uint32_t ev)
{
    HW32(f, 0x40) = ev;
    HW32(f, 0x38) = fn;
    HW32(f, 0x3c) = obj;
}
