/* Carried from Izanagi overrides/003bb330.c (func_003bb330): P3 0048d200 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0048d200 (112 bytes): number of usable entries of a table object. arg0+0xC is the kind
 * and arg0+8 the raw count: kind 2 gives count - 3, kind 1 gives count - 2. Any other kind reports
 * error {0x102, func_004c1d10(1)} through func_004c1c50 and returns 0. */

s32 func_0048d200(u8 *arg0)
{
    s32 kind;
    s32 err[2];

    kind = *(s32 *)(arg0 + 0xC);
    if (kind == 2) {
        return *(s32 *)(arg0 + 8) - 3;
    }
    if (kind == 1) {
        return *(s32 *)(arg0 + 8) - 2;
    }
    err[0] = 0x102;
    err[1] = func_004c1d10(1);
    func_004c1c50(err);
    return 0;
}
