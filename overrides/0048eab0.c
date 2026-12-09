/* Carried from Izanagi overrides/003bcbe0.c (func_003bcbe0): P3 0048eab0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0048eab0 (152 bytes): destroys a list of 16-byte entries. arg0 + arg1 is the list header (+0
 * count, +4 entries). When entries exist func_0048dd70 runs on each and the block is freed through the
 * slot 0x0096017C. The header is cleared and arg0 returned. */

extern void p4c_003bbea0_003bcbe0(u8 *p) __asm__("func_0048dd70");

typedef void (*P4FreeFn_003bcbe0)(void *p);

u8 *func_0048eab0(u8 *arg0, s32 arg1)
{
    u8 *hdr;
    s32 i;

    hdr = arg0 + arg1;
    if (*(u32 *)(hdr + 4) != 0) {
        if (*(s32 *)hdr > 0) {
            i = 0;
            do {
                p4c_003bbea0_003bcbe0(*(u8 **)(hdr + 4) + 16 * i);
                i += 1;
            } while (i < *(s32 *)hdr);
        }
        (*(P4FreeFn_003bcbe0 *)0x0096017C)(*(void **)(hdr + 4));
    }
    *(u32 *)(hdr + 4) = 0;
    *(u32 *)(hdr + 0) = 0;
    return arg0;
}
