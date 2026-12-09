/* Carried from Izanagi overrides/00489f80.c (mdlEffectEmitMaskedTagPair): P3 003294d0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* mdlEffectEmitMaskedTagPair (retail 0x003294D0): FRAME_1 = base | FBMSK 0x00FFFFFF, the alpha-only write mask. The retail body appends the register write to a GIF packet; the port sets the GL mask (src/render/p4gl_mdleffect.c). */
extern void p4gl_mdleffect_frame_mask(u32 orMask);

void mdlEffectEmitMaskedTagPair(void)
{
    p4gl_mdleffect_frame_mask(0x00FFFFFF);
}
