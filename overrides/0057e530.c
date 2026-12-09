/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* mwPlyGetCurFrm (retail 0x0057E530): the frame due now, or a record with a NULL buffer. The port's player (src/movie/mwply.c) fills the same record (MWS_FRM, the game's HSfdFrame). */
extern void p4pc_mwply_get_cur_frm(void *h, void *frmp);

int32_t func_0057e530(void *h, void *frmp)
{
    p4pc_mwply_get_cur_frm(h, frmp);
    return 0;
}
