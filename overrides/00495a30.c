/* Carried from Izanagi overrides/003c5510.c (func_003c5510): P3 00495a30 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00495a30 (retail 0x00495A30): constructor for RW plugin 0x502, registered in
 * code1_003c.c as func_004ca520(0x30, 0x502, func_00495a30, func_004959e0). Called by
 * _rwPluginRegistryInitObject as constructCB(object, offset, size).
 *
 * Transcribed from the retail disassembly (0x3c5510..0x3c55e8):
 * - gp-18704 (iGpffffbb60) = offset.
 * - When the construction count gp-18700 (iGpffffbb64) is 0, creates the entry freelist
 *   with func_004c3b50(12, 50, 4, 0x40502) into gp-18712 (iGpffffbb58). On NULL it stores
 *   NULL and returns 0. The retail cleanup call after that test is unreachable.
 * - Writes the entry descriptor at D_00960070 + offset, bumps the count, returns object.
 *
 * A trapped constructor returned 0, which made _rwPluginRegistryInitObject return NULL.
 * RwEngineStart then never reached func_00494930 (plugin 0x505), so the per-id freelist
 * at D_00960070 stayed NULL and kwlnInitSceneRig segfaulted in _rwFreeListAllocReal. */

s32 func_00495a30(s32 arg0, s32 arg1)
{
    extern u8 *func_004c3b50(s32 arg0, s32 arg1, s32 arg2, s32 arg3);
    extern u8 *iGpffffbb60;
    extern u8 *iGpffffbb58;
    extern s32 iGpffffbb64;
    extern u8 D_00960070[];
    u8 *p;

    iGpffffbb60 = (u8 *)arg1;
    if (iGpffffbb64 == 0) {
        iGpffffbb58 = func_004c3b50(0xC, 0x32, 4, 0x40502);
        if (iGpffffbb58 == NULL) {
            return 0;
        }
    }
    p = D_00960070 + (s32)iGpffffbb60;
    *(s16 *)(p + 0) = 1;
    p[0x8] = 3;
    p[0x9] = 4;
    p[0xA] = 5;
    p[0xC] = 1;
    p[0x10] = 2;
    p[0x18] = 6;
    p[0x28] = 4;
    p[0x29] = 8;
    p[0x2A] = 0;
    p[0x2B] = 1;
    p[0x2C] = 2;
    p[0x2D] = 0x10;
    iGpffffbb64 += 1;
    return arg0;
}
