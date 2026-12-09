/* Carried from Izanagi overrides/003cf610.c (func_003cf610): P3 0049faa0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* PS2AllNodeBody (retail 0x0049FAA0, the sky2 DMA draw). The port draws the atomic with OpenGL
 * (src/render/p4gl_atomic.c). packet is {privateData, 0, atomic}, built by func_0049f5d0. */
extern s32 p4gl_atomic_draw(void *atomic);

s32 func_0049faa0(void *packet, void *unused, s32 nI)
{
    (void)unused;
    (void)nI;
    return p4gl_atomic_draw(((void **)packet)[2]);
}
