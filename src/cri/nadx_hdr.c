/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADX header readers (subsystem "dec", nadx.h): the retail header functions at 0x00539ae0 (ADX_DecodeInfo), 0x00539c60
 * (ADX_DecodeInfoExVer), 0x00539cd8 (ADX_DecodeInfoExIdly), 0x00539ed8 (ADX_DecodeInfoExLoop) and 0x0053a358 (ADX_DecodeFooter) are served by the
 * clean readers of adx_hdr.c. They were checked against the literal translations call by call in shadow mode (docs/p3/AUDIO-NATIVE.md). */
#include <stdint.h>

#include "p4pc/gmem.h"

extern int32_t ADX_DecodeInfo(const uint8_t *ibuf, int32_t ibuflen, int16_t *dlen, int8_t *code, int8_t *bps, int8_t *blksize, int8_t *nch,
                              int32_t *sfreq, int32_t *total_nsmpl, int32_t *nsmpl_blk);
extern int32_t ADX_DecodeInfoExVer(const uint8_t *ibuf, int32_t ibuflen, uint8_t *ver, uint8_t *rev);
extern int32_t ADX_DecodeInfoExIdly(const uint8_t *ibuf, int32_t ibuflen, int16_t *idly_a, int16_t *idly_b);
extern int32_t ADX_DecodeInfoExLoop(const uint8_t *ibuf, int32_t ibuflen, int32_t *lp_ins_nsmpl, int16_t *nloop, int16_t *lp_type,
                                    int32_t *lp_spos, int32_t *lp_sofst, int32_t *lp_epos, int32_t *lp_eofst);
extern int32_t ADX_DecodeFooter(const uint8_t *ibuf, int32_t ibuflen, int16_t *dlen);

/* ADX_DecodeInfo(ibuf, ibuflen, &dlen, &code, &bps, &blklen, &nch, &sfreq, &total_nsmpl, &blknsmpl) */
int32_t func_00539ae0(void *ibuf, int32_t ibuflen, void *dlen, void *code, void *bps, void *blklen, void *nch, void *sfreq, void *total, void *blknsmpl)
{
    return ADX_DecodeInfo(ibuf, ibuflen, dlen, code, bps, blklen, nch, sfreq, total, blknsmpl);
}

/* ADX_DecodeInfoExVer(ibuf, ibuflen, &ver, &rev) */
int32_t func_00539c60(int32_t ibuf, int32_t ibuflen, void *ver, void *rev)
{
    return ADX_DecodeInfoExVer(P4_G2H((uint32_t)ibuf), ibuflen, ver, rev);
}

/* ADX_DecodeInfoExIdly(ibuf, ibuflen, idly_a[2], idly_b[2]) */
int32_t func_00539cd8(int32_t ibuf, int32_t ibuflen, int32_t idly_a, int32_t idly_b)
{
    return ADX_DecodeInfoExIdly(P4_G2H((uint32_t)ibuf), ibuflen, P4_G2H((uint32_t)idly_a), P4_G2H((uint32_t)idly_b));
}

/* ADX_DecodeInfoExLoop(ibuf, ibuflen, &lp_ins_nsmpl, &nloop, &lp_type, &lp_spos, &lp_sofst, &lp_epos, &lp_eofst) */
int32_t func_00539ed8(void *ibuf, int32_t ibuflen, void *ins, void *nloop, void *type, void *spos, void *sofst, void *epos, void *eofst)
{
    return ADX_DecodeInfoExLoop(ibuf, ibuflen, ins, nloop, type, spos, sofst, epos, eofst);
}

/* ADX_DecodeFooter(ibuf, ibuflen, &dlen) */
int32_t func_0053a358(int32_t ibuf, int32_t ibuflen, void *dlen)
{
    return ADX_DecodeFooter(P4_G2H((uint32_t)ibuf), ibuflen, dlen);
}
