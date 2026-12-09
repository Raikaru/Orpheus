/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_SetOutVol (retail wrapper of PS2RNA_SetOutVol). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*. */
extern void AXRNA_SetOutVol(void *rna, int vol);
void func_00541b88(void *rna, int vol)
{
    AXRNA_SetOutVol(rna, vol);
}
