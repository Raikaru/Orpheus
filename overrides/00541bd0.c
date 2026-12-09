/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXRNA_SetBitPerSmpl (retail wrapper of PS2RNA_SetBitPerSmpl). Persona 3 FES: the ADXRNA wrapper answered by the host renderer (AXRNA, src/platform/sound/axrna.c) instead of the IOP renderer behind PS2RNA, whose
 * init starts SJX/DTX and calls the IOP's DTX server over SIF RPC (docs/p3/M2-REPORT.md). Izanagi's ADXRNA_* wrappers are the same: they call AXRNA_*.
 * The decomp's symbol covers the six thunks 0x00541BD0..0x00541C48; only this first one is bound. */
extern void AXRNA_SetBitPerSmpl(void *rna, int bps);
void func_00541bd0(void *rna, int bps)
{
    AXRNA_SetBitPerSmpl(rna, bps);
}
