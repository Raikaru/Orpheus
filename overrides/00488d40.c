/* Carried from Izanagi overrides/003b6e70.c (func_003b6e70): P3 00488d40 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00488d40 (RpRandom module 0x10C open callback, registered by func_00488fe0 through
 * func_004ca520; func_00488cd0 is the matching close): allocates the 0x7C-byte generator state
 * (hint 0x0004010C) into the module's engine-block slot at 0x00960070 + iGpffffba88, points the
 * slot's second and third words at the state's words and its fourth at the state's end, and seeds
 * the generator with 0x9A319039. Returns arg0 on success and 0 when the allocation fails.
 *
 * This is the decomp's NON_MATCHING body (same behaviour as retail), checked against the retail
 * asm. */

s32 func_00488d40(s32 arg0)
{
    u8 **base;
    u8 *(*alloc)(s32 size, s32 flags) = *(u8 *(**)(s32, s32))0x00960178;

    base = (u8 **)(D_00960070 + iGpffffba88);
    *base = alloc(0x7C, 0x4010C);
    if (*base != NULL) {
        base[1] = *base + 0xC;
        base[2] = *base;
        base[3] = *base + 0x7C;
        RpRandomSeed(0x9A319039, (u8 *)base);
        return arg0;
    }
    return 0;
}
