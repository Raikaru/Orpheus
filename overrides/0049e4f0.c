/* Carried from Izanagi overrides/003cdfa0.c (func_003cdfa0): P3 0049e4f0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0049e4f0 (172 bytes): destroys a table of objects (arg0: +0 count, +4.. the object pointers) from
 * the last entry to the first, then frees the table through the slot 0x0096017C. An object whose first
 * word is set only has its word +0x10 cleared; one whose word +4 is set likewise; an object with neither
 * goes through func_0049cc30 and func_004c47e0. */

extern void p4c_003cc6e0_003cdfa0(u8 *p) __asm__("func_0049cc30");
extern void p4c_003e1ea0_003cdfa0(u32 p) __asm__("func_004c47e0");

typedef void (*P4FreeFn_003cdfa0)(void *p);

void func_0049e4f0(u8 *arg0)
{
    s32 i;

    if (*(s32 *)arg0 != 0) {
        i = *(s32 *)arg0 - 1;
        for (;;) {
            u8 *obj = *(u8 **)(arg0 + 4 + 4 * i);

            if (obj != (u8 *)0) {
                if (*(u32 *)obj != 0 || *(u32 *)(obj + 4) != 0) {
                    *(u32 *)(obj + 0x10) = 0;
                } else {
                    p4c_003cc6e0_003cdfa0(obj);
                    p4c_003e1ea0_003cdfa0((u32)obj);
                }
            }
            if (i == 0) {
                break;
            }
            i -= 1;
        }
    }
    (*(P4FreeFn_003cdfa0 *)0x0096017C)(arg0);
}
