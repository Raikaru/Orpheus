/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Retail 003fe630: RenderWare driver plugin registration (_rwDeviceRegisterPlugin, called
 * from RwEngineInit in decomp src/renderware/core/badevice.c). Retail allocates the driver
 * pools and registers the driver's plugin table. Each result is kept in a retail gp global
 * at 0x007D2CF0 - N (N = 18120, 18124, 18128). A negative result returns 0. The last call's
 * result is returned as (result >= 0).
 *
 * The retail body is in decomp src/rw/basky.c (sky2 driver, excluded), so its `// FUN_`
 * marker is not in a built unit and an overrides/ file cannot attach to it. The first call
 * is retail func_004cdf00, a one-line wrapper that calls func_004c61b0 with 0x0077E6B0
 * prepended; that wrapper is not compiled, so the call is made directly here.
 *
 * Without this, RwEngineInit fails, RwEngineOpen never fills dOpenDevice, and the game
 * reaches RwEngineSetVideoMode with no device. */
#include <stdint.h>

#include "p4pc/gmem.h"

extern int32_t func_004c61b0(void *, int32_t, int32_t, void *, void *, void *);
extern int32_t func_004ca000(int32_t, int32_t, void *, void *, void *);   /* the translated function takes three pointers (0 here) */
extern int32_t func_004d13b0(int32_t, int32_t, void *, void *, void *);
extern int32_t func_004c81a0(int32_t, void *, void *, void *);
/* The texture plugin's stream callbacks (read, write: port-owned in src/render/p4gl_native.c; size: skyGetSizeTexCB). */
extern void func_004d83c0(void);
extern void func_004d8440(void);
extern int32_t func_004d84a0(uint32_t *texture);

int32_t func_004e00e0(void)
{
    int32_t r;

    r = func_004c61b0((void *)P4_G2H(0x0077E6B0u), 92, 1036, 0, 0, 0);
    P4_GPDATA(int32_t, -16968) = r;
    if (r < 0) {
        return 0;
    }

    r = func_004ca000(216, 1036, 0, 0, 0);
    P4_GPDATA(int32_t, -16972) = r;
    if (r < 0) {
        return 0;
    }

    r = func_004d13b0(0, 272, 0, 0, 0);
    P4_GPDATA(int32_t, -16976) = r;
    if (r < 0) {
        return 0;
    }

    r = func_004c81a0(272, (void *)func_004d83c0, (void *)func_004d8440, (void *)func_004d84a0);
    P4_GPDATA(int32_t, -16976) = r;
    return r >= 0;
}
