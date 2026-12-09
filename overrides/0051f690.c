/* Carried from Izanagi overrides/0043dc50.c (func_0043dc50): P3 0051f690 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* Retail 0043dc50: returns the word at 0x00782F30 (a libmc2 pointer, `lw v0,0x70(0x710000)`). */
u8 *func_0051f690(void)
{
    extern u8 *D_00782F30;

    return D_00782F30;
}
