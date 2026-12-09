/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* func_004adca0 (retail 0x004ADCA0, 32 bytes): `RwFreeListAlloc(*(u32 *)0x0095ED8C, 0x301A3)` as a tail call through the engine's allocator slot 0x00960188
 * (`lw $v0, 0x960188; jr $v0`: a computed tail call, which tools/p3/mips2c_ee.py does not translate). Hand-written, like the other overrides of the RwFreeList
 * entry points; the Rt2d scene reader of 0x004aeea0 allocates its 0x301A3 blocks (a 3.7 free list's node) through it. */
typedef void *(*P3FreeListAllocFn)(unsigned pool, unsigned hint);

void *func_004adca0(void)
{
    return (*(P3FreeListAllocFn *)0x00960188)(*(unsigned *)0x0095ED8C, 0x301A3);
}
