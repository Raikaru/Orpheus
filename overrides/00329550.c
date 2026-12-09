/* Carried from Izanagi overrides/0048a000.c (mdlEffectEmitTagPair) and 00185370.c (FldNoiseEmitPlain): retail 0x00329550 (mdlFileRestoreFrame1Packet) is the twin of both
 * (norm-exact, so tools/p3/carry_overrides.py skipped it as claimed by several P4 functions): FRAME_1 = base, restoring the frame write mask. The retail body opens a
 * GIF packet (_rwDMAOpenVIFPkt, 0x004d59d0) and appends the register write; the port sets the GL mask (src/render/p4gl_mdleffect.c). The masked pair 003294d0 is the carried
 * counterpart: without this file the billboard effect (mdlEffectDrawProjectedBillboard) trapped in the DMA call and wrote through the ring pointer. */
extern void p4gl_mdleffect_frame_mask(u32 orMask);

void mdlFileRestoreFrame1Packet(void)
{
    p4gl_mdleffect_frame_mask(0);
}
