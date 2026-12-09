/* Carried from Izanagi overrides/004147a0.c (func_004147a0): P3 004f6140 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004f6140: finalises a registry after its entries were added. Runs func_004f50a0, then
 * func_004f5520(reg), func_004f57f0(reg, &var) and func_004f5a90(reg, &var), returning the first
 * non-zero result; when all pass it runs func_004f5d90(reg, var), which compacts the table, and
 * returns 0 (retail's func_004f5d90 always returns 0). */
s32 func_004f6140(u8 *reg)
{
    s32 var = 0;
    s32 r;

    r = func_004f50a0((s32)reg);
    if (r != 0) {
        return r;
    }
    r = func_004f5520((s32)reg);
    if (r != 0) {
        return r;
    }
    r = func_004f57f0((s32)reg, &var);
    if (r != 0) {
        return r;
    }
    r = func_004f5a90(reg, (u8 **)&var);
    if (r != 0) {
        return r;
    }
    func_004f5d90((s32)reg, var);
    return 0;
}
