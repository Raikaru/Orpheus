/* Carried from Izanagi overrides/003dd760.c (func_003dd760): P3 004bfbb0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004bfbb0 (112 bytes): initializes the timer-callback state block at 0x0095FF10.
 * 0x0095FF14 = arg0 (the limit); 0x0095FF18, 0x0095FF10, 0x0095FF24 = 0; 0x0095FF38 and
 * 0x0095FF34 = 1; the gp-0x48B0 slot (0x007CE8BC) = 0; the gp-0x48AC slot (0x007CE8C0) is set to
 * func_00503160(0x0095FF30) (creates the object described by that block); 0x0095FF1C = 1.
 * gp is 0x007D2CF0. */

void func_004bfbb0(s32 arg0)
{
    *(s32 *)0x0095FF14 = arg0;
    *(s32 *)0x0095FF18 = 0;
    *(s32 *)0x0095FF10 = 0;
    *(s32 *)0x0095FF24 = 0;
    *(s32 *)0x0095FF38 = 1;
    *(s32 *)0x007CE8BC = 0;
    *(s32 *)0x0095FF34 = 1;
    *(s32 *)0x007CE8C0 = func_00503160((u8 *)0x0095FF30);
    *(s32 *)0x0095FF1C = 1;
}
