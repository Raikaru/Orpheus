/* Carried from Izanagi overrides/005159a0.c (func_005159a0): P3 00589d10 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* Retail 005159a0: reads word +0x131c of the 0x74-byte record `param_2`. */
unsigned int func_00589d10(int param_1, int param_2)
{
    return *(u32 *)(param_1 + param_2 * 0x74 + 0x131c);
}
