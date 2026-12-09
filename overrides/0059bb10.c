/* Carried from Izanagi overrides/005277a0.c (func_005277a0): P3 0059bb10 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* Retail 005277a0: links record param_2 (0x44 bytes, table at +0x1f44) slot param_3 to
 * record param_4 (0x74 bytes, table at +0x135c): slot <- param_4, back-link <- param_2. */
void func_0059bb10(int param_1, int param_2, int param_3, int param_4)
{
    *(int *)(param_3 * 4 + param_1 + param_2 * 0x44 + 0x1f44) = param_4;
    *(int *)(param_1 + param_4 * 0x74 + 0x135c) = param_2;
}
