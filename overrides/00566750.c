/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* P3 0x00566750, the ROFS core's stop behind the volume interface's stop slot: retail locks and calls the ROFS driver's stop (0x00566180) on its
 * own file object. The host's ROFS device hands out host window handles (rofs_host.c), so the stop is the host's. */
extern void p4pc_rofs_stop(void *handle);

void func_00566750(void *handle)
{
    p4pc_rofs_stop(handle);
}
