/* Carried from Izanagi overrides/003c4390.c (func_003c4390): P3 00494e30 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00494e30 (1072 bytes): reads a light-style chunk (type 1, version in [0x35000, 0x37003), otherwise {2, func_004c1d10(0x80000004)} goes to
 * func_004c1c50) from the stream arg0 and returns the new node (0 on failure). The 0x1C-byte body (zeroed first) holds the colour bytes at +4, a word at +0xC (nonzero: an
 * attached object follows as a chunk of type 6, read with func_004c83c0) and three floats at +0x10, +0x14, +0x18. The node comes from the pool at
 * *(u32 *)(0x00960070 + *(s32 *)0x007CE840) (gp-0x4920; gp is 0x007D2CF0), allocator slot 0x00960188, tag 0x30007: it starts with colour bytes 0xFF, reference count
 * (halfword +0x18) 1, words +0 and +8 = 0, the floats at 0x0077DD78 / 0x0077DD7C / 0x0077DD80 and is added to the list at 0x0077DD60 (func_004c64b0); then it takes the body's values and
 * func_004c5a50(0x0077DD60, stream, node) reads the extensions after zeroing *(u32 *)0x007CE83C and *(u32 *)0x007CE838 (gp-0x4924 / gp-0x4928): on success a nonzero
 * first one is passed to func_004c5c30(0x0077DD60, first, node, second); on failure the node is released: the last reference unlinks it (func_004c6560), destroys +0 (func_004d0f00) and frees
 * it (slot 0x0096018C), otherwise the count is decremented. Every failure after the allocation releases it the same way. */

extern s32 p4c_003df050_003c4390(s32 stream, s32 type, void *size, void *version) __asm__("func_004c1600");
extern void p4c_003df4d0_003c4390(s32 *err) __asm__("func_004c1c50");
extern s32 p4c_003df590_003c4390(s32 code, ...) __asm__("func_004c1d10");
extern s32 p4c_003e2910_003c4390(s32 stream, void *buf, s32 n) __asm__("func_004c5250");
extern s32 p4c_003e3110_003c4390(u32 list, u32 stream, u8 *obj) __asm__("func_004c5a50");
extern void p4c_003e32f0_003c4390(u32 list, u32 a, u8 *obj, u32 b) __asm__("func_004c5c30");
extern void p4c_003e3b70_003c4390(u32 list, u8 *p) __asm__("func_004c64b0");
extern void p4c_003e3c20_003c4390(u32 list, u8 *obj) __asm__("func_004c6560");
extern u32 p4c_003e6430_003c4390(u32 stream) __asm__("func_004c83c0");
extern void p4c_003ef3a0_003c4390(u32 obj) __asm__("func_004d0f00");

typedef void *(*P4PoolAllocFn_003c4390)(u32 pool, u32 tag);
typedef void (*P4PoolFreeFn_003c4390)(u32 pool, u32 obj);

static void p4_release_003c4390(u8 *node)
{
    if (*(s16 *)(node + 0x18) == 1) {
        p4c_003e3c20_003c4390(0x0077DD60, node);
        if (*(u32 *)node != 0) {
            p4c_003ef3a0_003c4390(*(u32 *)node);
        }
        *(u32 *)node = 0;
        (*(P4PoolFreeFn_003c4390 *)0x0096018C)(*(u32 *)(0x00960070 + *(s32 *)0x007CE840), (u32)node);
    } else {
        *(s16 *)(node + 0x18) = (s16)(*(s16 *)(node + 0x18) - 1);
    }
}

u8 *func_00494e30(u32 arg0)
{
    u32 size = 0;
    u32 version = 0;
    u8 body[0x1C];
    u8 *node;
    s32 err[2];
    u32 i;

    for (i = 0; i < 0x1C; i++) {
        body[i] = 0;
    }
    if (p4c_003df050_003c4390(arg0, 1, &size, &version) == 0) {
        return (u8 *)0;
    }
    if (version < 0x35000 || !(version < 0x37003)) {
        err[0] = 2;
        err[1] = p4c_003df590_003c4390(0x80000004);
        p4c_003df4d0_003c4390(err);
        return (u8 *)0;
    }
    if (p4c_003e2910_003c4390(arg0, body, size) != (s32)size) {
        return (u8 *)0;
    }
    node = (u8 *)(*(P4PoolAllocFn_003c4390 *)0x00960188)(*(u32 *)(0x00960070 + *(s32 *)0x007CE840), 0x30007);
    if (node != (u8 *)0) {
        node[4] = 0xFF;
        node[5] = 0xFF;
        node[6] = 0xFF;
        node[7] = 0xFF;
        *(u16 *)(node + 0x18) = 1;
        *(u32 *)node = 0;
        *(u32 *)(node + 8) = 0;
        *(u32 *)(node + 0xC) = *(u32 *)0x0077DD78;
        *(u32 *)(node + 0x10) = *(u32 *)0x0077DD7C;
        *(u32 *)(node + 0x14) = *(u32 *)0x0077DD80;
        p4c_003e3b70_003c4390(0x0077DD60, node);
    }
    if (node == (u8 *)0) {
        return (u8 *)0;
    }
    node[4] = body[4];
    node[5] = body[5];
    node[6] = body[6];
    node[7] = body[7];
    *(u32 *)(node + 0xC) = *(u32 *)(body + 0x10);
    *(u32 *)(node + 0x10) = *(u32 *)(body + 0x14);
    *(u32 *)(node + 0x14) = *(u32 *)(body + 0x18);
    *(u32 *)node = 0;
    if (*(u32 *)(body + 0xC) != 0) {
        if (p4c_003df050_003c4390(arg0, 6, 0, &version) == 0) {
            p4_release_003c4390(node);
            return (u8 *)0;
        }
        if (version < 0x35000 || !(version < 0x37003)) {
            p4_release_003c4390(node);
            err[0] = 2;
            err[1] = p4c_003df590_003c4390(0x80000004);
            p4c_003df4d0_003c4390(err);
            return (u8 *)0;
        }
        *(u32 *)node = p4c_003e6430_003c4390(arg0);
    }
    *(u32 *)0x007CE83C = 0;
    *(u32 *)0x007CE838 = 0;
    if (p4c_003e3110_003c4390(0x0077DD60, arg0, node) == 0) {
        p4_release_003c4390(node);
        return (u8 *)0;
    }
    if (*(u32 *)0x007CE83C != 0) {
        p4c_003e32f0_003c4390(0x0077DD60, *(u32 *)0x007CE83C, node, *(u32 *)0x007CE838);
    }
    return node;
}
