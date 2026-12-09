/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* mwPlySetFrmSync (retail 0x0057E378): frame-sync mode of a player (1: no frame is skipped). The port's player (src/movie/mwply.c). */
extern void p4pc_mwply_set_frm_sync(void *h, int32_t sw);

void func_0057e378(void *h, int32_t sw)
{
    p4pc_mwply_set_frm_sync(h, sw);
}
