/* Carried from Izanagi overrides/003c4220.c (func_003c4220): P3 00494cc0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00494cc0 (136 bytes): drops one reference of the object arg0 (halfword +0x18). With a count above
 * 1 it only decrements; at 1 func_004c6560(0x0077DD60, obj) and func_00494d50(obj, 0) run and the object
 * is returned to the freelist through the slot 0x0096018C (pool = *(0x00960070 + *(s32 *)0x007CE840),
 * gp-0x4920). Returns 1. */

extern void p4c_003c42b0_003c4220(u8 *obj, s32 flag) __asm__("func_00494d50");
extern void p4c_003e3c20_003c4220(u32 list, void *obj) __asm__("func_004c6560");

typedef void (*P4FreeListFn_003c4220)(u32 pool, u8 *obj);

s32 func_00494cc0(u8 *arg0)
{
    if (*(s16 *)(arg0 + 0x18) != 1) {
        *(s16 *)(arg0 + 0x18) = (s16)(*(s16 *)(arg0 + 0x18) - 1);
        return 1;
    }
    p4c_003e3c20_003c4220(0x0077DD60, arg0);
    p4c_003c42b0_003c4220(arg0, 0);
    (*(P4FreeListFn_003c4220 *)0x0096018C)(*(u32 *)(0x00960070 + *(s32 *)0x007CE840), arg0);
    return 1;
}
