/* Carried from Izanagi overrides/003d7c50.c (func_003d7c50): P3 004b92d0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004b92d0 (120 bytes): drops one reference of the object at arg0[0x14] (count at +0x40). When it
 * reaches zero the object is returned to the freelist through the slot 0x0096018C (pool *(u32 *)0x007CE8B0 =
 * gp-0x48B8; gp is 0x007D2CF0) and func_004b6980(arg0) runs. Returns 1. */

extern void p4c_003d5300_003d7c50(u8 *obj) __asm__("func_004b6980");

typedef void (*P4FreeListFn_003d7c50)(u32 pool, u8 *obj);

s32 func_004b92d0(u8 *arg0)
{
    u8 *obj;

    obj = *(u8 **)(arg0 + 0x14);
    *(s32 *)(obj + 0x40) = *(s32 *)(obj + 0x40) - 1;
    if (*(s32 *)(obj + 0x40) == 0) {
        (*(P4FreeListFn_003d7c50 *)0x0096018C)(*(u32 *)0x007CE8B0, *(u8 **)(arg0 + 0x14));
        p4c_003d5300_003d7c50(arg0);
    }
    return 1;
}
