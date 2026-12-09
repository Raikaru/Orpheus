/* Carried from Izanagi overrides/003dc370.c (func_003dc370): P3 004bda10 is its identical twin (norm-prefix); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004bda10 (288 bytes): reads a chunk list from the stream arg0 and returns the object that func_004d0c30() created
 * for it, or 0 on failure. A 4-byte header (two halfwords: count a at +0, mode b at +2) is read with func_004c5250 (a short
 * read returns 0) and the object p = func_004d0c30() (0 fails). With b = 0 each of the a entries is read by func_004bccd0(arg0, &p) (which may
 * replace p). With b > 0 the current context is saved (func_004d11f0) and set to p (func_004d11d0(p)); each of the a entries
 * must be read by func_004bd4e0(arg0) (a failure restores the saved context and returns 0); the context is restored at the end.
 * Returns p. */

extern void p4c_003db630_003dc370(s32 s, u32 *p) __asm__("func_004bccd0");
extern s32 p4c_003dbe40_003dc370(s32 s) __asm__("func_004bd4e0");
extern s32 p4c_003e2910_003dc370(s32 s, void *b, s32 n) __asm__("func_004c5250");
extern u32 p4c_003ef0d0_003dc370(void) __asm__("func_004d0c30");
extern void p4c_003ef6b0_003dc370(u32 c) __asm__("func_004d11d0");
extern u32 p4c_003ef6d0_003dc370(void) __asm__("func_004d11f0");

u32 func_004bda10(s32 arg0)
{
    u16 hdr[2];
    u32 p;
    u32 saved;
    u32 i;

    if (p4c_003e2910_003dc370(arg0, hdr, 4) < 4) {
        return 0;
    }
    p = p4c_003ef0d0_003dc370();
    if (p == 0) {
        return 0;
    }
    if (hdr[1] > 0) {
        saved = p4c_003ef6d0_003dc370();
        p4c_003ef6b0_003dc370(p);
        for (i = 0; i < hdr[0]; i++) {
            if (p4c_003dbe40_003dc370(arg0) == 0) {
                p4c_003ef6b0_003dc370(saved);
                return 0;
            }
        }
        p4c_003ef6b0_003dc370(saved);
        return p;
    }
    for (i = 0; i < hdr[0]; i++) {
        p4c_003db630_003dc370(arg0, &p);
    }
    return p;
}
