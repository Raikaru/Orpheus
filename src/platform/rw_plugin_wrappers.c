/* Persona 3 FES RenderWare plugin-registration wrappers (retail 0x004CA000, 0x004C7D00, 0x004C81A0, 0x004D13B0), transcribed from the retail asm.
 * Each is a register shuffle that tail-calls the registry's AddPlugin (0x004C61B0, 6 arguments: registry, size, id, constructor, destructor,
 * copy constructor) or AddPluginStream (0x004C5960, 5 arguments: registry, id, read, write, get-size) with the registry's address in the first
 * argument: the registry is a retail data block, so its address is a constant. Both callees are retail code (traps until they have a body). */
#include <stdint.h>

#include "p4pc/guest.h"

extern int32_t func_004c61b0(void *registry, int32_t a1, int32_t a2, void *a3, void *a4, void *a5);
extern int32_t func_004c5960(void *registry, int32_t a1, void *a2, void *a3, void *a4);

#define REG(addr) ((void *)P4_G2H(addr))

/* 0x004CA000: the engine-level (RwEngine) plugin registry at 0x0077E5E0. */
int32_t func_004ca000(int32_t a0, int32_t a1, void *a2, void *a3, void *a4)
{
    return func_004c61b0(REG(0x0077E5E0u), a0, a1, a2, a3, a4);
}

/* 0x004D13B0: RwTextureRegisterPlugin (registry 0x0077E6D0). */
int32_t func_004d13b0(int32_t a0, int32_t a1, void *a2, void *a3, void *a4)
{
    return func_004c61b0(REG(0x0077E6D0u), a0, a1, a2, a3, a4);
}

/* 0x004C7D00: stream-plugin registration on the registry at 0x0077E670. */
int32_t func_004c7d00(int32_t a0, void *a1, void *a2, void *a3)
{
    return func_004c5960(REG(0x0077E670u), a0, a1, a2, a3);
}

/* 0x004C81A0: RwTextureRegisterPluginStream (registry 0x0077E6D0). */
int32_t func_004c81a0(int32_t a0, void *a1, void *a2, void *a3)
{
    return func_004c5960(REG(0x0077E6D0u), a0, a1, a2, a3);
}

/* 0x004F72D0 and 0x004F72F0: the sky2 Im3D platform pipeline creators (`jr ra; li v0,1`, P4 0x00415930 and 0x00415950, which the P4 library calls
 * as _rwIm3DCreatePlatformTransformPipeline / _rwIm3DCreatePlatformRenderPipelines): they report success without building a PS2 pipeline, as retail
 * does when the GL device draws. A trap here made _rwIm3DOpen fail and with it every RenderWare module's start. */
int32_t func_004f72d0(void) { return 1; }
int32_t func_004f72f0(void) { return 1; }
