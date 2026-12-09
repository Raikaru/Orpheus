/* Carried from Izanagi overrides/003bb3a0.c (func_003bb3a0): P3 0048d270 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0048d270 (256 bytes): reads entry arg1 of the table arg0 into arg2. arg0+0xC is the kind and
 * arg0+8 the raw count (usable entries: kind 2 gives count - 3, kind 1 count - 2; any other kind
 * reports error {0x102, func_004c1d10(1, arg1)} and leaves 0 usable). The entries are 12-byte float
 * triples at arg0+0x14. For 0 <= arg1 < usable, the triple is copied to arg2 and arg2 returned.
 * Otherwise it reports error {0x102, func_004c1d10(0x80000003, 0x0077DCC0)} through func_004c1c50
 * and returns 0. */

u8 *func_0048d270(u8 *arg0, s32 arg1, f32 *arg2)
{
    s32 kind;
    s32 usable;
    s32 err[2];

    if (arg1 >= 0) {
        kind = *(s32 *)(arg0 + 0xC);
        if (kind == 2) {
            usable = *(s32 *)(arg0 + 8) - 3;
        } else if (kind == 1) {
            usable = *(s32 *)(arg0 + 8) - 2;
        } else {
            err[0] = 0x102;
            err[1] = func_004c1d10(1, arg1);
            func_004c1c50(err);
            usable = 0;
        }
        if (arg1 < usable) {
            f32 *p = (f32 *)(*(u8 **)(arg0 + 0x14) + arg1 * 12);

            arg2[0] = p[0];
            arg2[1] = p[1];
            arg2[2] = p[2];
            return (u8 *)arg2;
        }
    }
    err[0] = 0x102;
    err[1] = func_004c1d10(0x80000003, 0x0077DCC0);
    func_004c1c50(err);
    return (u8 *)0;
}
