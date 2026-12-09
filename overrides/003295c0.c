/* Carried from Izanagi overrides/0048a070.c (mdlEffectEmitValuePacket): P3 003295c0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* mdlEffectEmitValuePacket (retail 0x003295C0): CLAMP_1 = arg0. The retail body appends the register write to a GIF packet; the port records the clamp override that texture binds follow (src/render/p4gl_mdleffect.c). */
extern void p4gl_mdleffect_clamp_set(s64 clamp);

void mdlEffectEmitValuePacket(u64 arg0)
{
    p4gl_mdleffect_clamp_set((s64)arg0);
}
