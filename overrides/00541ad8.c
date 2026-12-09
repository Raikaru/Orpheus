/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_GetNumRoom (retail wrapper of PS2RNA_GetNumRoom). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*. */
extern int AXRNA_GetNumRoom(void *rna);
int func_00541ad8(void *rna)
{
    return AXRNA_GetNumRoom(rna);
}
