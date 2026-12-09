/* Carried from Izanagi overrides/0043c6a0.c (func_0043c6a0): P3 0051e0e0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* Retail 0043c6a0: absolute value of a 32-bit integer (libmc2). */
int func_0051e0e0(int param_1)
{
    if (param_1 < 0) {
        param_1 = -param_1;
    }
    return param_1;
}
