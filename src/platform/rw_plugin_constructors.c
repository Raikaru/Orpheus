/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Retail 003c95a0 (0x00499AF0..0x003c9638): constructor for RW plugin 0x507, registered in
 * code1_003c.c as func_004ca520(0xC, 0x507, func_00499af0, func_00499a80). Called by
 * _rwPluginRegistryInitObject as constructCB(object, offset).
 *
 * No built unit has a `// FUN_00499AF0` marker (the decomp's C body is only in the unbuilt
 * code1_003c_cw119.c), so the trap stub would otherwise return 0 and fail the registry init.
 * This is a transcription of the retail code:
 * - iGpffffbb70 (gp-18688) = offset.
 * - Returns 0 when func_0049c6c0() is 0.
 * - Creates a freelist with func_004c3b60(16, 8, 4, 1, 0x0095DF30, 0x4000B) and stores it at
 *   D_00960070 + offset. Returns 0 on NULL. 0x004C3B60 is a 16-byte thunk to 0x004C3970 (the full create); this
 *   calls 0x004C3970, which returns a host pointer in every build (the P4 library's FreeListCreate, or the clean
 *   layer's RwFreeListCreateAndPreallocateSpace), whereas the thunk's own result class is the layer's integer
 *   (func_003e1220, the guest word) with plcore-mem and the library's pointer without.
 * - Points slot+4 and slot+8 at slot+4 (an empty list head), bumps iGpffffbb74 (gp-18684),
 *   and returns the object. */
#include <stdint.h>

#include "p4pc/gmem.h"

extern int32_t func_0049c6c0(void);
extern void *func_004c3970(int32_t arg0, int32_t arg1, int32_t arg2, int32_t arg3, void *arg4,    /* RwFreeListCreateAndPreallocateSpace: a host pointer, the same row with and without the clean layer */
                             int32_t arg5);
#define iGpffffbb70 P4_GPDATA(int32_t, 0xbb70)
#define iGpffffbb74 P4_GPDATA(int32_t, 0xbb74)
#define D_00960070 P4_GARRAY(uint8_t, 0x00960070u)

int32_t func_00499af0(int32_t object, int32_t offset)
{
    void *alloc;
    int32_t *slot;

    iGpffffbb70 = offset;
    if (func_0049c6c0() == 0) {
        return 0;
    }

    alloc = func_004c3970(16, 8, 4, 1, P4_G2H(0x0095DF30u), 0x4000B);
    slot = (int32_t *)(D_00960070 + iGpffffbb70);
    slot[0] = (int32_t)P4_H2G(alloc);
    if (slot[0] == 0) {
        return 0;
    }

    slot[1] = P4_H2G(&slot[1]);
    slot[2] = slot[1];
    iGpffffbb74 += 1;
    return object;
}

/* Retail 003c4140: RpMaterialCreate. Its decomp body is only in the unbuilt code1_003c_cw119.c, so no
 * marker override can reach it; retail callers (the PTank create callback, FldShadow_*) would hit the
 * trap stub. The decomp's named RpMaterialCreate (bamateri.c) is that source: it allocates from the
 * material freelist (module globals at 0x00960070 + the offset at 0x007CE840), sets reference count 1,
 * colour white, no texture or pipeline, the default surface properties and runs the plugin
 * constructors. */
extern void *RpMaterialCreate(void);

void *func_00494be0(void)
{
    return RpMaterialCreate();
}
