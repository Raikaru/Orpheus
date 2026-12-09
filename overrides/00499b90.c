/* Carried from Izanagi overrides/003c9640.c (func_003c9640): P3 00499b90 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_00499b90 (136 bytes): runs the pipeline of an object that has a use count. arg0+0x84 (u16) is the
 * count; with 0 the object is returned untouched. Otherwise the pipeline is arg0[0x7C], else
 * (*(u32 *)0x00960074)[0x6C], else *(0x00960070 + *(s32 *)0x007CEB28 + 0x40) (gp-0x4648); it runs as
 * func_004f2e70(pipeline, arg0, 1). Returns arg0, or 0 when that call returns 0. */

extern s32 p4c_004114d0_003c9640(s32 a, u8 *obj, s32 c) __asm__("func_004f2e70");

u8 *func_00499b90(u8 *arg0)
{
    u8 *pipe;

    if (!(*(u16 *)(arg0 + 0x84) > 0)) {
        return arg0;
    }
    pipe = *(u8 **)(arg0 + 0x7C);
    if (pipe == (u8 *)0) {
        pipe = *(u8 **)(*(u8 **)0x00960074 + 0x6C);
        if (pipe == (u8 *)0) {
            pipe = *(u8 **)(0x00960070 + *(s32 *)0x007CEB28 + 0x40);
        }
    }
    if (p4c_004114d0_003c9640((s32)pipe, arg0, 1) == 0) {
        return (u8 *)0;
    }
    return arg0;
}
