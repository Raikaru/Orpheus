/* Carried from Izanagi overrides/003e9d50.c (RwFrameTranslate): P3 004cb890 is its identical twin (norm-exact-ambig-resolved); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004cb890 (retail 0x004CB890) is RwFrameRotate(frame, axis, angle, combineOp): it calls 0x004C31B0
 * (RwMatrixRotate) on the frame's modelling matrix (frame + 0x10) with its own arguments untouched, then
 * marks the hierarchy dirty. The decomp attributes this address to RwFrameTranslate (baframe.c, with
 * `#define RwMatrixTranslate func_004c31b0`), a function with no angle: built for x86 it dropped the
 * float angle that MIPS passes through $f12 and rotated by whatever was left, so every one of the
 * game's callers (36) rotated by garbage. RwFrameTranslate is 0x004CB750 (src/rw/baframe.c,
 * func_004cb750: RwMatrixTranslate 0x004C35D0). */
extern void *p4c_003e0870_003e9d50(void *matrix, const void *axis, float angle, int combineOp) __asm__("func_004c31b0");

void *func_004cb890(void *frame, const void *axis, float angle, int combineOp)
{
    p4c_003e0870_003e9d50(&((RwFrame *)frame)->modelling, axis, angle, combineOp);
    RwFrameUpdateObjects((RwFrame *)frame);
    return frame;
}
