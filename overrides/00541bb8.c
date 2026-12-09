/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_SetOutBalance (retail wrapper of PS2RNA_SetOutBalance). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*.
 * The AX renderer has no balance either (Izanagi: a no-op); ADXT keeps the value. */
void ADXRNA_SetOutBalance(void *rna, int bal)
{
    (void)rna;
    (void)bal;
}
