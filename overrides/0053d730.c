/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXF_ExecServer (retail 0x0053d730): one step of every used ADXF handle. The decomp's matched C at this address is a twin of P4's DTX_ExecServer
 * (it walks dtx_clnt); retail walks adxf_obj, which src/cri/nadx_adxf.c does. */
extern void nadx_adxf_exec_server(void);

void func_0053d730(void)
{
    nadx_adxf_exec_server();
}
