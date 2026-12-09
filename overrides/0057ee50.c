/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* mwPlyRelCurFrm (retail 0x0057EE50): releases the frame GetCurFrm handed out. The port's player keeps its own picture (src/movie/mwply.c). */
extern void p4pc_mwply_rel_cur_frm(void *h);

void func_0057ee50(void *h)
{
    p4pc_mwply_rel_cur_frm(h);
}
