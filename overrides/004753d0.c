/* Carried from Izanagi overrides/003a3500.c (_rpPTankSkyArraySize): P3 004753d0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004753d0 (368 bytes): byte size of a particle-tank instance buffer. arg0 is the particle
 * count n and arg1 the component flags. Each component adds (n * stride + pad) & ~15, with the stride in
 * the retail table words and pad 15 (0x4F for the 0x4 and 0x2 components):
 *
 *   0x01: stride 16        0x08: *(u32 *)0x007BC904   0x10: *(u32 *)0x007BC908
 *   0x04: *(u32 *)0x007BC90C (pad 0x4F)   0x02: *(u32 *)0x007BC910 (pad 0x4F)
 *   0x40: *(u32 *)0x007BC914   0x20: *(u32 *)0x007BC918   0x80: *(u32 *)0x007BC91C
 *   0x100: *(u32 *)0x007BC920
 *
 * Leaf function. */

s32 func_004753d0(s32 arg0, u32 arg1)
{
    s32 total;

    total = 0;
    if (arg1 & 0x1) {
        total += (arg0 * 16 + 0xF) & ~0xF;
    }
    if (arg1 & 0x8) {
        total += (arg0 * *(s32 *)0x007BC904 + 0xF) & ~0xF;
    }
    if (arg1 & 0x10) {
        total += (arg0 * *(s32 *)0x007BC908 + 0xF) & ~0xF;
    }
    if (arg1 & 0x4) {
        total += (arg0 * *(s32 *)0x007BC90C + 0x4F) & ~0xF;
    }
    if (arg1 & 0x2) {
        total += (arg0 * *(s32 *)0x007BC910 + 0x4F) & ~0xF;
    }
    if (arg1 & 0x40) {
        total += (arg0 * *(s32 *)0x007BC914 + 0xF) & ~0xF;
    }
    if (arg1 & 0x20) {
        total += (arg0 * *(s32 *)0x007BC918 + 0xF) & ~0xF;
    }
    if (arg1 & 0x80) {
        total += (arg0 * *(s32 *)0x007BC91C + 0xF) & ~0xF;
    }
    if (arg1 & 0x100) {
        total += (arg0 * *(s32 *)0x007BC920 + 0xF) & ~0xF;
    }
    return total;
}
