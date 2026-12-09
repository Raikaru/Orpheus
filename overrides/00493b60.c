/* Carried from Izanagi overrides/003c2a80.c (func_003c2a80): P3 00493b60 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00493b60 (236 bytes): releases one reference to an object. Returns 1.
 * The reference count is the halfword at +0xE. While it is above 1 it is only decremented. At 1 (or
 * less) the object is torn down: func_004c47e0(obj[0x58]) when set, halfword +0xC |= 0xFFF,
 * func_00495c80(obj[0x54]) (and the field cleared) when set, func_004c6560(0x0077DD20, obj), the buffer
 * at +0x5C freed through the slot 0x0096017C (and cleared), func_00495260(obj + 0x20), the count
 * decremented to its final value and the object itself freed through 0x0096017C. */

extern void p4c_003c49a0_003c2a80(void *p) __asm__("func_00495260");
extern void p4c_003c5760_003c2a80(u32 p) __asm__("func_00495c80");
extern void p4c_003e1ea0_003c2a80(u32 p) __asm__("func_004c47e0");
extern void p4c_003e3c20_003c2a80(u32 list, void *obj) __asm__("func_004c6560");

typedef void (*P4FreeFn_003c2a80)(void *ptr);

s32 func_00493b60(u8 *arg0)
{
    if (*(s16 *)(arg0 + 0xE) - 1 > 0) {
        *(s16 *)(arg0 + 0xE) = (s16)(*(s16 *)(arg0 + 0xE) - 1);
        return 1;
    }
    if (*(u32 *)(arg0 + 0x58) != 0) {
        p4c_003e1ea0_003c2a80(*(u32 *)(arg0 + 0x58));
    }
    *(u16 *)(arg0 + 0xC) = (u16)(*(u16 *)(arg0 + 0xC) | 0xFFF);
    if (*(u32 *)(arg0 + 0x54) != 0) {
        u32 p = *(u32 *)(arg0 + 0x54);

        *(u32 *)(arg0 + 0x54) = 0;
        p4c_003c5760_003c2a80(p);
    }
    p4c_003e3c20_003c2a80(0x0077DD20, arg0);
    if (*(u32 *)(arg0 + 0x5C) != 0) {
        u32 p = *(u32 *)(arg0 + 0x5C);

        *(u32 *)(arg0 + 0x5C) = 0;
        (*(P4FreeFn_003c2a80 *)0x0096017C)((void *)p);
    }
    p4c_003c49a0_003c2a80(arg0 + 0x20);
    *(s16 *)(arg0 + 0xE) = (s16)(*(s16 *)(arg0 + 0xE) - 1);
    (*(P4FreeFn_003c2a80 *)0x0096017C)(arg0);
    return 1;
}
