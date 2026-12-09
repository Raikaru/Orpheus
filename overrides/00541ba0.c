/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_SetOutPan (retail wrapper of PS2RNA_SetOutPan). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*. */
extern void AXRNA_SetOutPan(void *rna, int ch, int pan);
void func_00541ba0(void *rna, int ch, int pan)
{
    AXRNA_SetOutPan(rna, ch, pan);
}
