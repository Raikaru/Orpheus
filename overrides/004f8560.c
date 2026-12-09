/* Carried from Izanagi overrides/00416bc0.c (RpHAnimCompressedKeyFrameStreamRead): P3 004f8560 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004f8560: stream read of an RtAnimInterpolatorInfo type 2 animation (registered by
 * func_004f8e10). anim: +4 keyframe count, +0x10 keyframe array (24-byte frames), +0x14 custom data
 * (24 bytes). Per frame: +4 the time (func_004c18b0), +8 fourteen bytes of packed key data
 * (func_004c1850), then a word that is the byte offset of the previous frame (func_004c1910), stored
 * back as a pointer at +0. The custom data follows. Returns anim, or 0 when a read fails. */
extern s32 p4c_003df300_00416bc0(s32 stream, void *dst, s32 n) __asm__("func_004c18b0");
extern s32 p4c_003df2a0_00416bc0(s32 stream, void *dst, s32 n) __asm__("func_004c1850");
extern s32 p4c_003df360_00416bc0(s32 stream, void *dst, s32 n) __asm__("func_004c1910");

u8 *func_004f8560(s32 stream, u8 *anim)
{
    u8 *frames = *(u8 **)(anim + 0x10);
    u8 *custom = *(u8 **)(anim + 0x14);
    s32 i;
    u8 *kf = frames;
    s32 offset;

    for (i = 0; i < *(s32 *)(anim + 4); i++, kf += 24) {
        if (!p4c_003df300_00416bc0(stream, kf + 4, 4)) {
            return (u8 *)0;
        }
        if (!p4c_003df2a0_00416bc0(stream, kf + 8, 14)) {
            return (u8 *)0;
        }
        if (!p4c_003df360_00416bc0(stream, &offset, 4)) {
            return (u8 *)0;
        }
        *(u8 **)kf = frames + (u32)offset / 24u * 24u;
    }
    return p4c_003df300_00416bc0(stream, custom, 24) ? anim : (u8 *)0;
}
