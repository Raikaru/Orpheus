/* Carried from Izanagi overrides/003bb0d0.c (func_003bb0d0): P3 0048cfa0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0048cfa0 (spline plugin, module 0x102 open callback, registered by func_0048dcf0
 * through func_004ca520; func_0048cf00 is the matching close): reference-counted set-up of the
 * spline tables. The count lives in the retail gp global at 0x007D2CF0 - 17724. The first open
 * builds the basis tables (func_0048ad20) and the natural-spline matrices of order 4..10
 * (func_0048af80), kept in the retail slots 0x0095DE50 + 4 * (order - 4). If a matrix cannot
 * be built, the matrices already built are freed and cleared, and the open fails; a failure
 * reports error code 3 for module 0x102. Returns arg0 on success, 0 on failure.
 *
 * Direct transliteration of the retail code. */

typedef void (*P4SplineFreeFn)(void *p);

extern s32 func_0048ad20(void);
extern f32 *func_0048af80(s32 n);

s32 func_0048cfa0(s32 arg0)
{
    s32 *refcount = (s32 *)(0x007D2CF0 - 17724);
    u32 *slots = (u32 *)0x0095DE40;
    P4SplineFreeFn release = *(P4SplineFreeFn *)0x0096017C;
    s32 err[2];
    s32 order;
    s32 k;

    if (*refcount != 0) {
        *refcount = *refcount + 1;
        return arg0;
    }

    if (func_0048ad20() != 0) {
        for (order = 4; order <= 10; order++) {
            slots[order] = (u32)func_0048af80(order);
            if (slots[order] == 0) {
                for (k = order - 1; k >= 4; k--) {
                    release((void *)slots[k]);
                    slots[k] = 0;
                }
                goto fail;
            }
        }
        *refcount = *refcount + 1;
        return arg0;
    }

fail:
    err[0] = 258;
    err[1] = func_004c1d10(3);
    func_004c1c50(err);
    return 0;
}
