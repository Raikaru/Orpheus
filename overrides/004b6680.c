/* Carried from Izanagi overrides/003d5000.c (func_003d5000): P3 004b6680 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004b6680: registers one 48-byte record (12 words, word 0 = plugin id)
 * in the 16-entry table at retail 0x0095FBE0. The record count lives at
 * retail 0x007CE8A0 (gp-relative). Returns 1 when stored; returns 0 when the
 * id is already present (error 0) or the table is full (error 1). The error
 * path reports pluginID 439 through _rwerror/RwErrorSet, as the retail code. */

typedef struct P4RwError {
    u32 pluginID;
    s32 errorCode;
} P4RwError;

s32 func_004b6680(u32 *arg0)
{
    u32 *table = (u32 *)0x0095FBE0;
    s32 *count = (s32 *)0x007CE8A0;
    P4RwError err;
    s32 i;

    if (*count >= 16) {
        err.pluginID = 439;
        err.errorCode = func_004c1d10(1);
        func_004c1c50((void *)&err);
        return 0;
    }

    for (i = 0; i < *count; i++) {
        if (arg0[0] == table[i * 12]) {
            err.pluginID = 439;
            err.errorCode = func_004c1d10(0);
            func_004c1c50((void *)&err);
            return 0;
        }
    }

    for (i = 0; i < 12; i++) {
        table[*count * 12 + i] = arg0[i];
    }
    *count += 1;
    return 1;
}
