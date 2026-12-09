/* Carried from Izanagi overrides/003ceeb0.c (func_003ceeb0): P3 0049f340 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0049f340 (436 bytes): size of the native mesh data of a world sector (_rpWorldSectorNativeSize). 0 unless the owner
 * object func_0049a170(arg0) has bit 0x1000000 in its flags word (+8); otherwise 0x10 plus, for each block b of the mesh cache at arg0 + the offset word
 * at gp - 0x48D8 (0x007CE888), the payload length b[2] - (b[8] - b) plus 8. */

extern u8 *p4c_003c9c20_003ceeb0(u8 *o) __asm__("func_0049a170");

u32 func_0049f340(u8 *arg0)
{
    u32 size = 0;
    u32 *cache;
    u32 i;
    u32 *b;

    if ((*(u32 *)((u8 *)p4c_003c9c20_003ceeb0(arg0) + 8) & 0x1000000) == 0) {
        return 0;
    }
    size += 0x10;
    cache = *(u32 **)(arg0 + *(s32 *)0x007CE888);
    for (i = 0; i < cache[0]; i++) {
        b = (u32 *)cache[1 + i];
        size += (b[2] - (b[8] - (u32)b)) + 8;
    }
    return size;
}
