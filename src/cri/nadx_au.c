/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXB formats other than ADX (subsystem "adxb", nadx.h): the AIFF, AU, PCM-block (SPSD) and AC-3 header readers and block steps, and
 * ADXB_Init. Persona 3 plays ADX only; these ran in no route. They are written from the retail instructions on the ADXB object of
 * nadx_obj.h, and unlike the translations they replace they hand the header parsers (ADX_DecodeInfoAiff / ADX_DecodeInfoAu, which take ten and
 * eleven pointers) all of their arguments: the translations passed eight and left the last ones to stale stack.
 *
 * A format is told apart by the header: `fmttype` 3 AIFF, 4 AU, 15 AC-3 here (ADX itself is 1, see nadx_b.c); `cdctype` is the codec within the
 * format (for AIFF 1 when the samples are 8-bit, for AU what the header says). */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"
#include "nadx_obj.h"

#define NADX_AC3_HOOK 0x007836B0u /* a function word: the AC-3 decoder's step */

extern int32_t func_005364a8(void *ibuf, int32_t len, int16_t *dlen, int8_t *code, int8_t *bps, int8_t *blksize, int8_t *nch, int32_t *sfreq,
                             int32_t *total_nsmpl, int32_t *nsmpl_blk);   /* ADX_DecodeInfoAiff */
extern int32_t func_00536d80(void *ibuf, int32_t len, int16_t *dlen, int8_t *code, int8_t *bps, int8_t *blksize, int8_t *nch, int32_t *sfreq,
                             int32_t *total_nsmpl, int32_t *nsmpl_blk, int32_t *cdc);   /* ADX_DecodeInfoAu */
extern void func_005372a8(void *adxb);   /* ExecOne: AU, mu-law */
extern void func_00537128(void *adxb);   /* ExecOne: AU, 16-bit */
extern void func_00536f90(void *adxb);   /* ExecOne: AU, the rest */
extern int32_t func_0054cd80(int32_t xpd);   /* ADXPD status */
extern void func_0054cb78(void);   /* ADXPD_Init */
extern int32_t func_005374e8(void);
extern int32_t func_00537770(int32_t a);

/* ADXB_ExecOneAc3: the decoder's step when an AC-3 decoder is attached (+0xc0). */
int32_t func_00535e58(void *adxb)
{
    NadxB *b = adxb;

    if (S32(b, 192) == 0)
        return 0;
    return ((int32_t(*)(void *))p4_fn_g2h_sig(P4_G32(NADX_AC3_HOOK), P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(adxb);
}

/* ADXB_DecodeHeaderAc3: an AC-3 stream has no header to read: one channel of 16 bits, 48 kHz, 1536 samples a frame, no loop, endless; 1 when an
 * AC-3 decoder is attached, else 0. */
int32_t func_00535e88(void *adxb, void *ibuf, int32_t len)
{
    NadxB *b = adxb;

    (void)ibuf;
    (void)len;
    if (S32(b, 192) == 0)
        return 0;
    b->hdcdflag = 1;
    b->bps = 16;
    b->nch = 1;
    b->blklen = 127;
    b->blknsmpl = 1536;
    b->sfreq = 48000;
    b->total_nsmpl = 0x7fffffff;
    b->cof = 0;
    b->lp_ins_nsmpl = 0;
    b->nloop = 0;
    b->lp_type = 0;
    b->lp_spos = b->lp_sofst = b->lp_epos = b->lp_eofst = 0;
    b->fmttype = 15;
    b->dp.nch = 1;
    b->dp.blksize = 127;
    b->dp.blknsmpl = 1536;
    b->dp.pcmbuf = b->pcmbuf;
    b->dp.pcmbsize = b->pcmbsize;
    b->dp.pcmbdist = b->pcmbdist;
    b->curwpos = 0;
    b->total_ndecsmpl = 0;
    return 1;
}

/* ADXB_CheckAc3: the AC-3 sync word 0x0B77, in either byte order, at the first or the second 16 bytes of the stream. */
int32_t func_00535f38(const uint8_t *ibuf)
{
    int i;

    for (i = 0; i < 17; i += 16)
        if ((ibuf[i] == 0x0b && ibuf[i + 1] == 0x77) || (ibuf[i] == 0x77 && ibuf[i + 1] == 0x0b))
            return 1;
    return 0;
}

/* ADXB_ExecOneAu: one step by the codec: 2 mu-law, 1 16-bit, else the rest. */
int32_t func_00537450(void *adxb)
{
    NadxB *b = adxb;

    if (b->cdctype == 2)
        func_005372a8(adxb);
    else if (b->cdctype == 1)
        func_00537128(adxb);
    else
        func_00536f90(adxb);
    return 0;
}

/* What every header reader leaves in the object once the file's header is parsed: the loop fields cleared, the request of the next decode
 * ready (channels, frame size and samples, the output ring). */
static void header_done(NadxB *b, int16_t fmttype)
{
    b->lp_eofst = 0;
    b->lp_epos = 0;
    b->lp_sofst = 0;
    b->lp_spos = 0;
    b->lp_ins_nsmpl = 0;
    b->cof = 0;
    b->lp_type = 0;
    b->nloop = 0;
    b->dp.nch = b->nch;
    b->dp.blksize = b->blklen;
    b->dp.blknsmpl = b->blknsmpl;
    b->dp.pcmbuf = b->pcmbuf;
    b->dp.pcmbsize = b->pcmbsize;
    b->dp.pcmbdist = b->pcmbdist;
    b->fmttype = fmttype;
    b->curwpos = 0;
    b->total_ndecsmpl = 0;
}

/* ADXB_DecodeHeaderAiff: the data length of the header (0 when it cannot be read). */
int32_t func_005365b8(void *adxb, void *ibuf, int32_t len)
{
    NadxB *b = adxb;
    int16_t dlen = 0;

    b->hdcdflag = 1;
    if (func_005364a8(ibuf, len, &dlen, &b->code, &b->bps, &b->blklen, &b->nch, &b->sfreq, &b->total_nsmpl, &b->blknsmpl) < 0)
        return 0;
    header_done(b, 3);
    b->cdctype = b->bps == 8 ? 1 : 0;
    return dlen;
}

/* ADXB_DecodeHeaderAu: the same for an AU header, whose codec comes from the header. */
int32_t func_00536e90(void *adxb, void *ibuf, int32_t len)
{
    NadxB *b = adxb;
    int16_t dlen = 0;
    int32_t cdc = 0;

    b->hdcdflag = 1;
    if (func_00536d80(ibuf, len, &dlen, &b->code, &b->bps, &b->blklen, &b->nch, &b->sfreq, &b->total_nsmpl, &b->blknsmpl, &cdc) < 0)
        return 0;
    header_done(b, 4);
    b->cdctype = (int16_t)cdc;
    return dlen;
}

/* ADXB_ExecOneSpsd: a block of PCM that needs no decoding: when the ADXPD is idle ask the owner where to write, copy as many samples as the input,
 * the ring's room and the owner's room allow (a stereo block is split into the two rings), then report to the owner. */
int32_t func_00538d78(void *adxb)
{
    NadxB *b = adxb;

    if (b->stat == 1 && func_0054cd80((int32_t)b->xpd) == 0) {
        void *(*getwr)(void *, int32_t *, int32_t *, int32_t *) = p4_fn_g2h_sig(b->getwrfunc, P4_SIG(4, 0, 1, 1, 1, 1, 0, 0));
        int16_t *src = P4_G2H(b->dp.ibuf);
        int16_t *ring;
        int32_t n, i;

        getwr(P4_G2H(b->getwrobj), &b->dp.wpos, &b->dp.nroom, &b->dp.lp_nsmpl);
        n = b->dp.pcmbsize - b->dp.wpos;
        if (b->dp.nroom < n)
            n = b->dp.nroom;
        if (b->dp.niblk < n)
            n = b->dp.niblk;
        ring = (int16_t *)P4_G2H(b->dp.pcmbuf) + b->dp.wpos;
        if (b->nch == 2) {
            int16_t *ring2 = (int16_t *)P4_G2H(b->dp.pcmbuf) + (b->dp.pcmbdist + b->dp.wpos);

            for (i = 0; i < n; i++) {
                ring[i] = src[2 * i];
                ring2[i] = src[2 * i + 1];
            }
        } else {
            for (i = 0; i < n; i++)
                ring[i] = src[i];
        }
        b->stat = 2;
        b->total_decsmpl = n;
        b->total_decdtlen = n * b->nch * 2;
    }
    if (b->stat == 2) {
        void (*addwr)(void *, int32_t, int32_t) = p4_fn_g2h_sig(b->addwrfunc, P4_SIG(3, 0, 1, 0, 0, 0, 0, 0));

        addwr(P4_G2H(b->addwrobj), b->total_decdtlen, b->total_decsmpl);
        b->stat = 3;
    }
    return 0;
}

/* ADXB_Init: the ADXPD library, the format libraries, the 16 block decoders cleared. */
void func_00537790(void)
{
    func_0054cb78();
    func_005374e8();
    memset(P4_G2H(0x007838F0u), 0, 4160);
    func_00537770(0);
}
