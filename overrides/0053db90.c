/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXF_GetStat's locked wrapper (retail 0x0053DB90): the handles the port's ROFS/ADXF layer hands out are host windows (src/platform/files, P4AdxfHandle), not the decomp's
 * ADXF objects, and a status poll of a pending read is what lets the host transfer complete at the next frame boundary (p4pc_poll_devices): without it, H_Cdvd_ReadSync's
 * busy loop never yields to the server threads. The port's native (src/platform/files/sce_adxf.c) is the body. */
extern int p3dup_func_0053db90(void *handle);

void *func_0053db90(void *adxt)
{
    return (void *)(long)p3dup_func_0053db90(adxt);
}
