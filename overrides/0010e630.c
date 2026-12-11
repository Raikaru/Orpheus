/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* tmxCopyViaScratchpad (retail 0x0010E630), the bulk copy of the TMX loader (uttmx.c: pixels and palettes), the sound buffers and others: retail moves whole quadwords through the EE scratchpad
 * with DMA channels 9 and 8 (COP0 condition waits and DMAC registers). The port has neither; the copy is a memcpy of the whole quadwords (`size >> 4` of them: a tail of fewer
 * than 16 bytes is not copied, as in retail). Without it the decomp's asm statements make this a trap and every texture the TMX loader builds stays blank. */
void tmxCopyViaScratchpad(void* destination, const void* source, u32 size)
{
    memcpy(destination, source, (size >> 4) << 4);
}
