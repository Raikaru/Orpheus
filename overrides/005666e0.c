/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* P3 0x005666e0, the ROFS core's close behind the volume interface's close slot (0x0056c918): retail locks and calls the ROFS driver's close
 * (0x00565bc0) on its own file object. The host's ROFS device hands out host window handles (rofs_host.c), so the close is the host's. */
extern void p4pc_rofs_close(void *handle);

void func_005666e0(void *handle)
{
    p4pc_rofs_close(handle);
}
