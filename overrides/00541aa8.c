/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_GetTime (retail wrapper of PS2RNA_GetTime). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*.
 * PS2RNA_GetTime reports no count and 48000 (its IOP clock is not modelled by the EE side either). */
void ADXRNA_GetTime(void *rna, int *ncount, int *tscale)
{
    (void)rna;
    *ncount = 0;
    *tscale = 48000;
}
