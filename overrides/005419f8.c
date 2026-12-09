/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_Create (retail wrapper of PS2RNA_Create). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*.
 * Retail takes (sj, maxnch); AXRNA_Create reads either order. */
extern void *AXRNA_Create(unsigned int arg0, unsigned int arg1);
void *func_005419f8(unsigned int sj, unsigned int maxnch)
{
    return AXRNA_Create(sj, maxnch);
}
