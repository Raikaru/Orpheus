/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* The VBLANK_START callback kwln00198010 registers (func_004fa4b8, the third argument of the kwln init): it runs the CRI vsync pass (ADXM_ExecVint, 0x00540ea8,
 * which wakes the ADXM server threads), then `sync; ei`. The port has no interrupt controller to re-enable (as Izanagi's twin override, 0x00100e30), and the two
 * asm statements would make the decomp's C a trap. */
s32 func_00197fe0(void)
{
    func_00540ea8();
    return 0;
}
