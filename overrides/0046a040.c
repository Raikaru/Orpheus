/* Carried from Izanagi overrides/0039ae90.c (func_0039ae90): P3 0046a040 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0046a040 (176 bytes): duplicates a block of 20-byte entries between two owners. Both
 * keep a block header at owner + *(s32 *)0x007CE748 (gp-0x4A10; gp is 0x007D2CF0): +0 entry
 * count, +8 the entry array. arg1 is the source and arg0 the destination. A source count of 0 or
 * less does nothing. Otherwise 20*count bytes come from the allocator at 0x00960178 (tag 0x30105)
 * into the destination's +8; when that fails it returns 0, else the destination's count is set and
 * the entries are copied (the port's memcpy, func_00521250). Returns arg0. */

typedef void *(*P4AllocFn)(u32 size, u32 tag);
extern void *p4_memcpy(void *dst, const void *src, u32 n) __asm__("func_00521250");

s32 func_0046a040(s32 arg0, s32 arg1)
{
    u8 *src;
    u8 *dst;
    s32 count;
    s32 bytes;

    src = (u8 *)(arg1 + *(s32 *)0x007CE748);
    count = *(s32 *)src;
    dst = (u8 *)(arg0 + *(s32 *)0x007CE748);
    if (count <= 0) {
        return arg0;
    }
    bytes = count * 0x14;
    *(void **)(dst + 8) = (*(P4AllocFn *)0x00960178)((u32)bytes, 0x30105);
    if (*(u8 **)(dst + 8) == (u8 *)0) {
        return 0;
    }
    *(s32 *)dst = *(s32 *)src;
    p4_memcpy(*(u8 **)(dst + 8), *(u8 **)(src + 8), (u32)bytes);
    return arg0;
}
