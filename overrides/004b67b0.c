/* Carried from Izanagi overrides/003d5130.c (func_003d5130): P3 004b67b0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004b67b0 (144 bytes): finds a table record by id. The table starts at 0x0095FBE0 with 0x30-byte
 * records whose first word is the id; the record count is *(s32 *)0x007CE8A0 (gp-0x48CC; gp is
 * 0x007D2CF0). Returns the record, or reports error {0x1B7, func_004c1d10(2)} through func_004c1c50
 * and returns 0. */

extern void p4c_003df4d0_003d5130(s32 *err) __asm__("func_004c1c50");
extern s32 p4c_003df590_003d5130(s32 code, ...) __asm__("func_004c1d10");

u8 *func_004b67b0(u32 arg0)
{
    s32 count;
    s32 i;
    u32 *rec;

    count = *(s32 *)0x007CE8A0;
    rec = (u32 *)0x0095FBE0;
    for (i = 0; i < count; i++) {
        if (arg0 == rec[0]) {
            return (u8 *)(0x0095FBE0 + 0x30 * i);
        }
        rec += 12;
    }
    {
        s32 err[2];

        err[0] = 0x1B7;
        err[1] = p4c_003df590_003d5130(2);
        p4c_003df4d0_003d5130(err);
    }
    return (u8 *)0;
}
