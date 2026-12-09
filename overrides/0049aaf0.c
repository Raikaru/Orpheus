/* Carried from Izanagi overrides/003ca5a0.c (func_003ca5a0): P3 0049aaf0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_0049aaf0 (module 0x509 engine-open callback, registered by func_0049be50 through
 * func_004ca520(0xC, 0x509, open, close)): `offset` is the module's offset in the RenderWare
 * engine block at 0x00960070 (kept in the retail global gp-18664 = 0x007CE878). Creates the
 * module's two 24-byte-entry free lists into block words 0 and 1
 * (entries per block and preallocated blocks come from the retail globals at gp-21848/-21844
 * and gp-21840/-21836; the free-list headers are the in-place structs at 0x0095DF90 and
 * 0x0095DF60; hint 0x00040507), sets the engine-block halfword at 0x00960078 to 1, clears block
 * word 2 and counts the instance in gp-18660. A failed second free list destroys the first and
 * returns 0. Returns the engine pointer on success.
 *
 * Direct transliteration of the retail code. */

extern s32 func_004c3b60(s32 size, s32 blockSize, s32 alignment, s32 prealloc, void *space, s32 hint);

#define P4_GP_WORD(off) (*(s32 *)(0x007D2CF0 + (off)))

void *func_0049aaf0(void *engine, s32 offset)
{
    u32 *block;

    P4_GP_WORD(-17528) = offset;
    block = (u32 *)(0x00960070 + P4_GP_WORD(-17528));
    block[0] = func_004c3b60(24, P4_GP_WORD(-20736), 4, P4_GP_WORD(-20732), (void *)0x0095DF90, 0x00040507);
    if (block[0] == 0)
        return NULL;

    block = (u32 *)(0x00960070 + P4_GP_WORD(-17528));
    block[1] = func_004c3b60(24, P4_GP_WORD(-20728), 4, P4_GP_WORD(-20724), (void *)0x0095DF60, 0x00040507);
    if (block[1] == 0) {
        func_004c3c30((u8 *)block[0]);
        ((u32 *)(0x00960070 + P4_GP_WORD(-17528)))[0] = 0;
        return NULL;
    }

    *(u16 *)0x00960078 = 1;
    ((u32 *)(0x00960070 + P4_GP_WORD(-17528)))[2] = 0;
    P4_GP_WORD(-17524) = P4_GP_WORD(-17524) + 1;
    return engine;
}
