/* Carried from Izanagi overrides/003de110.c (func_003de110): P3 004c06c0 is its identical twin (norm-exact); retargeted by
 * tools/p3/carry_overrides.py. */
/* func_004c06c0 (352 bytes): opens a path through the device list. When the device count at 0x0095FF18 is non-zero the path
 * arg0 is scanned (length from the strlen slot 0x00960164) for ':'; for each one the prefix up to and including it is
 * copied (func_00524828) and terminated, and the list at 0x0095FF10 (links in word 0) is searched for the first node whose name
 * at +0xC the compare slot 0x00960160 reports equal to the prefix (result 0). That device, or failing that the default
 * device at gp - 0x48B0 (0x007CE8BC), has its open function at +0x4C called as open(device, arg0) and its result returned. With no
 * device, the callback at 0x0095FF24 (when set) is called with 6 and 0 returned. */

extern u8 *p4c_00442de8_003de110(u8 *d, u8 *s, u32 n) __asm__("func_00524828");

typedef s32 (*P4StrlenFn_003de110)(u8 *s);
typedef s32 (*P4StrcmpFn_003de110)(u8 *a, u32 b);
typedef s32 (*P4OpenFn_003de110)(u8 *dev, u8 *path);
typedef void (*P4ErrFn_003de110)(s32 code);

s32 func_004c06c0(u8 *arg0)
{
    u8 buf[0x70];
    u32 len;
    u32 i;
    u8 *dev;
    u8 *node;

    if (*(u32 *)0x0095FF18 != 0) {
        len = (u32)(*(P4StrlenFn_003de110 *)0x00960164)(arg0);
        for (i = 0; i < len; i++) {
            if ((s8)arg0[i] == 0x3A) {
                p4c_00442de8_003de110(buf, arg0, i + 1);
                buf[i + 1] = 0;
                dev = (u8 *)0;
                for (node = *(u8 **)0x0095FF10; node != (u8 *)0; node = *(u8 **)node) {
                    if ((*(P4StrcmpFn_003de110 *)0x00960160)(buf, *(u32 *)(node + 0xC)) == 0) {
                        dev = node;
                        break;
                    }
                }
                if (dev != (u8 *)0) {
                    return (*(P4OpenFn_003de110 *)(dev + 0x4C))(dev, arg0);
                }
            }
        }
        dev = *(u8 **)0x007CE8BC;
        if (dev != (u8 *)0) {
            return (*(P4OpenFn_003de110 *)(dev + 0x4C))(dev, arg0);
        }
    }
    if (*(P4ErrFn_003de110 *)0x0095FF24 != (P4ErrFn_003de110)0) {
        (*(P4ErrFn_003de110 *)0x0095FF24)(6);
    }
    return 0;
}
