/* Carried from Izanagi overrides/003d86a0.c (func_003d86a0): P3 004b9d40 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004b9d40 (192 bytes): (arg0, arg1, arg2 = record {+4 = element size n, +8 = count c}): gets a scratch block of 3 * n bytes from the allocator slot 0x00960178 (tag 0x10000), calls
 * func_004b9ba0(arg0, arg2, i, arg1, scratch) for i = c - 1 down to 0 and sums the results, frees the scratch block with the slot 0x0096017C and returns the sum. */

extern s32 p4c_003d8500_003d86a0(u8 *a0, u8 *rec, s32 i, u32 a1, void *scratch) __asm__("func_004b9ba0");

typedef void *(*P4AllocFn_003d86a0)(u32 size, u32 tag);
typedef void (*P4FreeFn_003d86a0)(void *p);

s32 func_004b9d40(u8 *arg0, u32 arg1, u8 *arg2)
{
    s32 sum = 0;
    s32 i;
    void *scratch;

    scratch = (*(P4AllocFn_003d86a0 *)0x00960178)(*(u32 *)(arg2 + 4) * 3, 0x10000);
    for (i = *(s32 *)(arg2 + 8) - 1; i >= 0; i--) {
        sum += p4c_003d8500_003d86a0(arg0, arg2, i, arg1, scratch);
    }
    (*(P4FreeFn_003d86a0 *)0x0096017C)(scratch);
    return sum;
}
