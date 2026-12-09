/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXB, CRI's block decoder object (subsystem "dec", nadx.h): the pool of sixteen decoders, the stream-header step that sizes a decoder
 * for the file it is about to read, and the per-server-pass decode step that feeds the ADX decoder (nadx_pd.c) and tells the owner how much
 * PCM and input it consumed. An ADXB sits between the stream-joint decoder (ADXSJD, nadx_sjd.c), which owns it, and an ADXPD, which it owns.
 *
 * The decode step, for the ADX and AHX formats (the other formats the library knows, the raw PCM, AIFF, AU, WAV and SPSD readers, and the
 * Dolby decoder, are not used by the game and keep their retail functions; ADXB_ExecHndl and ADXB_DecodeHeader hand them on):
 *   - ExecOneAdx, when the decoder is idle, asks the owner where to write (getwr: a position in the output ring, the room, the samples until
 *     the loop trap), sizes a request with EvokeDecode so that it ends at the ring end, at the trap or at the end of the input, whichever
 *     is first, and starts the ADXPD;
 *   - when the ADXPD is done, EndDecode turns the frames it decoded into samples and bytes (a request that crosses the trap keeps only the
 *     samples before it), copies the samples that spilled past the ring end into its extra area, reports to the owner (addwr) and the object
 *     is DONE (stat 3) until the owner resets it.
 * stat: 0 idle, 1 requested, 2 decoding, 3 done. Format (fmttype): 0 ADX, 10 AHX, 1 WAV, 2 SPSD, 3 AIFF, 4 AU, 15 AC3. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"
#include "nadx_obj.h"
#include "p4pc/gmem.h"

#define NADX_ADXB_HOOK_AHXKEY 0x007838D8u   /* a guest code word: sets the AHX decoder's key from {0, k0, km, ka} */
#define NADX_ADXB_HOOK_PL2 0x007838DCu      /* a guest code word: called for every sample pair of a Pro Logic II expansion */
#define NADX_ADXB_ERRFLAG 0x007838ECu       /* set: header errors are not reported */
#define NADX_ADXB_DEFKEY 0x007838E4u        /* the default key triple (k0, km, ka) */

#define FMT_ADX 0
#define FMT_WAV 1
#define FMT_SPSD 2
#define FMT_AIFF 3
#define FMT_AU 4
#define FMT_AHX 10
#define FMT_AC3 15

extern void func_00539818(void);   /* ADXCRS_Lock */
extern void func_00539830(void);   /* ADXCRS_Unlock */
extern void func_0053ae60(const char *what, const char *why); /* ADX error report with two strings */
extern int32_t func_00523ac8(char *buf, const char *fmt, ...); /* the retail sprintf */
extern void func_00537528(const char *s, int32_t n, int16_t *k0, int16_t *km, int16_t *ka); /* ADXB key from a string */

extern int32_t func_0054cd80(uint32_t xpd);                                 /* ADXPD_GetStat */
extern int32_t func_0054ce78(uint32_t xpd);                                 /* ADXPD_GetNumBlk */
extern void func_0054cc98(void *xpd, int32_t sfreq, int32_t cof);       /* ADXPD_SetCoef */
extern void func_0054ccc0(void *xpd, int16_t *dly_a, int16_t *dly_b);   /* ADXPD_SetDly */
extern int32_t func_0054cd10(uint32_t xpd, int32_t k0, int32_t km, int32_t ka); /* ADXPD_SetKey */
extern uint32_t func_0054cbc8(void);                                        /* ADXPD_Create */
extern int32_t func_0054cd88(void *xpd, void *ibuf, int32_t nblk, void *l, void *r); /* ADXPD_EntryMono */
extern int32_t func_0054cde8(void *xpd, void *ibuf, int32_t nblk, void *l, void *r); /* ADXPD_EntryMono, right output given */
extern int32_t func_0054ce18(void *xpd);                                 /* ADXPD_Start */
extern int32_t func_0054ce60(void *xpd);                                 /* ADXPD_Reset */
extern int32_t func_0054ce90(uint32_t xpd);                                 /* ADXPD_ExecHndl */

extern int32_t func_00539ae0(void *, int32_t, void *, void *, void *, void *, void *, void *, void *, void *);   /* ADX_DecodeInfo */
extern int32_t func_00539c60(uint32_t ibuf, int32_t len, void *ver, void *rev);                                    /* ADX_DecodeInfoExVer */
extern int32_t func_00539cd8(uint32_t ibuf, int32_t len, uint32_t idly_a, uint32_t idly_b);                              /* ADX_DecodeInfoExIdly */
extern int32_t func_00539ed8(void *, int32_t, void *, void *, void *, void *, void *, void *, void *);           /* ADX_DecodeInfoExLoop */
extern int32_t func_00539be0(void *ibuf, int32_t len, void *cof);                                               /* ADX_DecodeInfoExADPCM2 */
extern int32_t func_0053a138(void *ibuf, int32_t len, void *ainflen, void *id, void *vol, void *pan);          /* ADX_DecodeInfoAinf */

extern void func_005379b0(void *adxb);                                  /* ADXB_Destroy */
extern int32_t func_00538460(void *adxb, int32_t nblk);                 /* ADXB_EvokeExpandSte */
extern void func_00538648(void *buf, int32_t size, int32_t dist, int32_t n); /* ADXB_CopyExtraBufSte */
extern void func_005386b8(void *buf, int32_t size, int32_t dist, int32_t n); /* ADXB_CopyExtraBufMono */

/* the formats the game does not use: their retail functions */
extern int32_t func_00536058(void *adxb);   /* ExecOneAhx */
extern int32_t func_00538d78(void *adxb);   /* ExecOneSpsd */
extern int32_t func_005369e8(void *adxb);   /* ExecOneAiff */
extern int32_t func_00537450(void *adxb);   /* ExecOneAu */
extern int32_t func_00539760(void *adxb);   /* ExecOneWav */
extern int32_t func_00535e58(void *adxb);   /* ExecOneAc3 */
extern int32_t func_00538ef0(void *ibuf);   /* ADXB_CheckSpsd */
extern int32_t func_005396f8(void *ibuf);   /* ADXB_CheckWav */
extern int32_t func_00536440(void *ibuf);   /* ADXB_CheckAiff */
extern int32_t func_00536d28(void *ibuf);   /* ADXB_CheckAu */
extern int32_t func_00535f38(const void *ibuf);   /* ADXB_CheckAc3 */
extern int32_t func_00538c80(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeaderSpsd */
extern int32_t func_00539148(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeaderWav */
extern int32_t func_005365b8(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeaderAiff */
extern int32_t func_00536e90(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeaderAu */
extern int32_t func_00535e88(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeaderAc3 */

static NadxB *b_pool(void)
{
    return P4_GPTR(NadxB, NADX_ADXB_POOL);
}

/* ---------------------------------------------------------------- small accessors */

/* adxb_set_errflag / adxb_get_errflag: whether header errors stay quiet. */
int32_t func_00537770(int32_t v)
{
    P4_G32(NADX_ADXB_ERRFLAG) = (uint32_t)v;
    return 0;
}

int32_t func_00537780(void)
{
    return (int32_t)P4_G32(NADX_ADXB_ERRFLAG);
}

int32_t func_00537f30(void *adxb)   /* ADXB_GetFormat */
{
    return ((NadxB *)adxb)->fmttype;
}

int32_t func_00537f38(void *adxb)   /* ADXB_GetSfreq */
{
    return ((NadxB *)adxb)->sfreq;
}

/* ADXB_GetNumChan: a mono stream expanded for Pro Logic II reports two channels. */
int32_t func_00537f40(void *adxb)
{
    NadxB *b = adxb;

    return b->nch == 1 && b->xdc != 0 ? 2 : b->nch;
}

/* ADXB_GetOutBps: the bits per sample the decoder writes: 16 for ADX, and for the PCM formats what their codec says. */
int32_t func_00537f78(void *adxb)
{
    NadxB *b = adxb;

    if (b->fmttype == FMT_ADX)
        return 16;
    if (b->fmttype == FMT_SPSD)
        return b->cdctype == 2 ? 4 : b->cdctype == 1 ? 8 : 16;
    if (b->fmttype == FMT_WAV)
        return b->cdctype == 2 ? 4 : 16;
    return 16;
}

int32_t func_00538010(void *adxb)   /* ADXB_GetLpStartOfst */
{
    return adxb ? ((NadxB *)adxb)->lp_sofst : 0;
}

/* ADXB_Start: an idle decoder is requested. */
int32_t func_00538348(void *adxb)
{
    NadxB *b = adxb;

    if (b->stat == 0)
        b->stat = 1;
    return 1;
}

/* ADXB_EntryData: hand the decoder the input it should decode from; its size in blocks follows from the block size (or, for PCM, the sample
 * width and channels). The running counters restart. */
int32_t func_005382c8(void *adxb, void *ibuf, int32_t ibuflen)
{
    NadxB *b = adxb;

    b->dp.ibuf = P4_H2G(ibuf);
    if (b->fmttype == FMT_ADX)
        b->dp.niblk = ibuflen / b->blklen;
    else
        b->dp.niblk = ibuflen / ((b->bps / 8) * b->nch);
    b->ndecsmpl = 0;
    b->cb_nbyte = 0;
    b->total_decsmpl = 0;
    b->total_decdtlen = 0;
    b->xec = 0;
    return 0;
}

/* memcpy2: copy 16-bit words, forwards. */
int32_t func_00538618(void *dst, void *src, int32_t nword)
{
    int16_t *d = dst;
    const int16_t *s = src;

    for (; nword > 0; nword--)
        *d++ = *s++;
    return 0;
}

/* adxb_ResetAinf: no AINF block yet: empty identifier, no default volume, pans unset (-128). */
int32_t func_00537858(void *adxb)
{
    NadxB *b = adxb;

    memset(b->ainf, 0, sizeof b->ainf);
    b->ainf_len = 0;
    b->def_outvol = 0;
    b->def_pan[0] = -128;
    b->def_pan[1] = -128;
    return 0;
}

/* ---------------------------------------------------------------- creation and the stream header */

/* ADXB_Create(maxnch, obuf, bsize, bdist): the first free block decoder with a fresh ADXPD, writing through the default getwr/addwr into the
 * output ring obuf (bsize samples, the channels bdist samples apart); 0 when none is free. */
int32_t func_00537890(int32_t maxnch, void *obuf, int32_t bsize, int32_t bdist)
{
    NadxB *pool = b_pool(), *b;
    int i;

    for (i = 0; i < NADX_POOL && pool[i].used != 0; i++)
        ;
    if (i == NADX_POOL)
        return 0;
    b = &pool[i];
    memset(b, 0, sizeof *b);
    b->used = 1;
    b->xpd = P4_H2G(P4_G2H(func_0054cbc8()));
    if (b->xpd == 0) {
        func_005379b0(b);
        return 0;
    }
    b->getwrfunc = 0x00537808u;                 /* adxb_DefGetWr */
    b->maxnch = maxnch;
    b->pcmbuf = P4_H2G(obuf);
    b->pcmbsize = bsize;
    b->pcmbdist = bdist;
    {
        extern void p3n_adxb_defaddwr(void) __asm__("func_00537838");

        b->addwrfunc = P4_FN_H2G(p3n_adxb_defaddwr);
    }
    b->getwrobj = P4_H2G(b);
    b->addwrobj = P4_H2G(b);
    func_00537858(b);
    return (int32_t)P4_H2G(b);
}

/* The key triple (k0, km, ka) that scrambles an ADX stream of header version `ver` and revision `rev`: none below version 4 or revision 8;
 * revisions 8..15 use the decoder's own key, or the library default when it has none; from 16 on a key string. Returns 0. */
static int32_t header_keys(NadxB *b, uint32_t ver, uint32_t rev, int32_t extra, int16_t *k0, int16_t *km, int16_t *ka)
{
    if (ver >= 4 && rev >= 16) {
        char text[32];

        func_00523ac8(text, (const char *)P4_G2H(0x007C1A08u), extra);
        func_00537528(text, 8, k0, km, ka);
        return 0;
    }
    if (ver < 4 || rev < 8) {
        *k0 = *km = *ka = 0;
        return 0;
    }
    if (*(uint32_t *)b->key == 0 && b->key[2] == 0) {
        const int16_t *def = P4_GPTR(int16_t, NADX_ADXB_DEFKEY);

        b->key[0] = def[0];
        b->key[1] = def[1];
        b->key[2] = def[2];
    }
    *k0 = b->key[0];
    *km = b->key[1];
    *ka = b->key[2];
    return 0;
}

int32_t func_005381c0(void *adxb, int32_t ver, int32_t rev, int32_t extra, void *k0, void *km, void *ka)
{
    return header_keys(adxb, (uint8_t)ver, (uint8_t)rev, extra, k0, km, ka);
}

/* What every format shares once its header is read: the decode parameters in the request block. */
static void set_request_geometry(NadxB *b)
{
    b->dp.nch = b->nch;
    b->dp.blksize = b->blklen;
    b->dp.blknsmpl = b->blknsmpl;
    b->dp.pcmbuf = b->pcmbuf;
    b->dp.pcmbsize = b->pcmbsize;
    b->dp.pcmbdist = b->pcmbdist;
    b->curwpos = 0;
}

/* ADXB_DecodeHeaderAdx(adxb, ibuf, ibuflen): read an ADX or AHX header into the decoder and size the ADXPD for it. Returns the header's
 * length in bytes, or 0 when the header does not hold what the decoder needs yet (the owner waits for more input), or -1 on an error. */
static int32_t decode_header_adx(void *adxb, void *ibuf, int32_t ibuflen)
{
    NadxB *b = adxb;
    int16_t dlen = 0;
    uint8_t ver, rev;
    int16_t key[4] = { 0, 0, 0, 0 }; /* {0, k0, km, ka}: what the AHX key hook takes */
    int16_t idly_a[2], idly_b[2];

    b->hdcdflag = 1;
    if (func_00539ae0(ibuf, ibuflen, &dlen, &b->code, &b->bps, &b->blklen, &b->nch, &b->sfreq, &b->total_nsmpl, &b->blknsmpl) < 0)
        return 0;
    if (b->code >= 5) {
        /* AHX: MPEG audio frames in an ADX container, decoded by the AHX decoder attached to this object; 96 samples per block. */
        void (*ahx_key)(void *ahx, int16_t *key);

        p3nat_cover("ADXB header: AHX");

        if (b->ahx == 0) {
            func_0053ae60((const char *)P4_G2H(0x007C19C0u), (const char *)P4_G2H(0x007C19E0u));
            return -1;
        }
        b->bps = 8;
        b->blklen = (int8_t)(b->nch * 0xC0);
        b->blknsmpl = 96;
        b->fmttype = FMT_AHX;
        b->cof = 0;
        b->nloop = 0;
        b->lp_type = 0;
        b->lp_ins_nsmpl = 0;
        b->lp_spos = b->lp_sofst = b->lp_epos = b->lp_eofst = 0;
        b->total_ndecsmpl = 0;
        if (func_00539c60(P4_H2G(ibuf), ibuflen, &ver, &rev) < 0)
            return 0;
        if (header_keys(b, ver, rev, b->total_nsmpl, &key[1], &key[2], &key[3]) < 0)
            return -1;
        ahx_key = P4_G32(NADX_ADXB_HOOK_AHXKEY) ? p4_fn_g2h_sig(P4_G32(NADX_ADXB_HOOK_AHXKEY), P4_SIG(2, 0, 1, 1, 0, 0, 0, 0)) : NULL;
        if (ahx_key)
            ahx_key(P4_G2H(b->ahx), key);
        p3nat_cover("ADXB header: AHX done");
    } else {
        int16_t keys[3];

        if (func_00539c60(P4_H2G(ibuf), ibuflen, &ver, &rev) < 0)
            return 0;
        if (header_keys(b, ver, rev, b->total_nsmpl, &keys[0], &keys[1], &keys[2]) < 0)
            return -1;
        func_0054cd10(b->xpd, keys[0], keys[1], keys[2]);
        if (func_00539be0(ibuf, ibuflen, &b->cof) < 0)
            return 0;
        if (func_00539cd8(P4_H2G(ibuf), ibuflen, P4_H2G(idly_a), P4_H2G(idly_b)) < 0)
            return 0;
        func_0054cc98(P4_G2H(b->xpd), b->sfreq, b->cof);
        func_0054ccc0(P4_G2H(b->xpd), idly_a, idly_b);
        func_00539ed8(ibuf, ibuflen, &b->lp_ins_nsmpl, &b->nloop, &b->lp_type, &b->lp_spos, &b->lp_sofst, &b->lp_epos, &b->lp_eofst);
        func_0053a138(ibuf, ibuflen, &b->ainf_len, b->ainf, &b->def_outvol, b->def_pan);
        b->fmttype = FMT_ADX;
    }
    set_request_geometry(b);
    return dlen;
}

/* ADXB_DecodeHeaderAdx(adxb, ibuf, ibuflen) */
int32_t func_005379f8(void *adxb, void *ibuf, int32_t ibuflen)
{
    return decode_header_adx(adxb, ibuf, ibuflen);
}

/* ADXB_DecodeHeader: the header reader of whichever format the first bytes announce (ADX's 0x8000 first); -1 for none. */
int32_t func_00537d90(void *adxb, void *ibuf, int32_t ibuflen)
{
    const uint8_t *p = ibuf;

    func_00537858(adxb);
    if ((uint32_t)(p[0] << 8 | p[1]) == 0x8000)
        return func_005379f8(adxb, ibuf, ibuflen);
    if (func_00538ef0(ibuf))
        return func_00538c80(adxb, ibuf, ibuflen);
    if (func_005396f8(ibuf))
        return func_00539148(adxb, ibuf, ibuflen);
    if (func_00536440(ibuf))
        return func_005365b8(adxb, ibuf, ibuflen);
    if (func_00536d28(ibuf))
        return func_00536e90(adxb, ibuf, ibuflen);
    if (func_00535f38(ibuf))
        return func_00535e88(adxb, ibuf, ibuflen);
    return -1;
}

/* ADXB_SetDefPrm: a headerless stream (raw 48 kHz stereo PCM) in the format the decoder was last told (rsv9a). */
int32_t func_00537cf0(void *adxb)
{
    NadxB *b = adxb;

    b->hdcdflag = 1;
    b->sfreq = 48000;
    b->nch = 2;
    b->bps = 16;
    b->total_nsmpl = 0x7fffffff;
    b->blklen = 127;
    b->fmttype = (int16_t)b->rsv9a;
    b->blknsmpl = 1024;
    b->cof = 0;
    b->nloop = 0;
    b->lp_type = 0;
    b->lp_ins_nsmpl = 0;
    b->lp_spos = b->lp_sofst = b->lp_epos = b->lp_eofst = 0;
    b->total_ndecsmpl = 0;
    set_request_geometry(b);
    b->dp.nch = 2;
    b->dp.blksize = 127;
    b->dp.blknsmpl = 1024;
    return 0x7fffffff;
}

/* ---------------------------------------------------------------- the decode step */

/* ADXB_EvokeExpandMono / Pl2: a request for the ADXPD of nblk frames at the ring's write position. */
static void evoke_mono(NadxB *b, int32_t nblk)
{
    void *xpd = P4_G2H(b->xpd);
    uint8_t *out = (uint8_t *)P4_G2H(b->dp.pcmbuf) + 2 * b->dp.wpos;

    func_0054cd88(xpd, P4_G2H(b->dp.ibuf), nblk, out, NULL);
    func_0054ce18(xpd);
}

static void evoke_pl2(NadxB *b, int32_t nblk)
{
    void *xpd = P4_G2H(b->xpd);
    uint8_t *out = (uint8_t *)P4_G2H(b->dp.pcmbuf) + 2 * b->dp.wpos;

    func_0054cde8(xpd, P4_G2H(b->dp.ibuf), nblk, out, out + 2 * b->dp.pcmbdist);
    func_0054ce18(xpd);
}

int32_t func_00538410(void *adxb, int32_t nblk)
{
    evoke_mono(adxb, nblk);
    return 1;
}

int32_t func_005384b8(void *adxb, int32_t nblk)
{
    evoke_pl2(adxb, nblk);
    return 1;
}

static int32_t min32(int32_t a, int32_t b)
{
    return a < b ? a : b;
}

/* ADXB_EvokeDecode: size and start one decode request. In blocks of blknsmpl samples per channel, the request is the least of the input held,
 * the room the owner offered (plus the samples the last block may overrun by when the trap lies beyond it), the blocks before the trap and
 * the blocks to the end of the ring (one more when the last block still starts inside it and only its tail passes the end). */
static void evoke_decode(NadxB *b)
{
    int32_t bs = b->dp.blknsmpl, niblk = b->dp.niblk / b->dp.nch;
    int32_t wpos = b->dp.wpos, nroom = b->dp.nroom, lppos = b->dp.lp_nsmpl, pcmbsize = b->dp.pcmbsize;
    int32_t ndelblk = (lppos + bs - 1) / bs;                 /* blocks up to and including the one holding the trap */
    int32_t nendsmpl = bs - 1 - (lppos + bs - 1) % bs;       /* samples of that block beyond the trap */
    int32_t nendblk = (pcmbsize - wpos + bs - 1) / bs;       /* blocks to the end of the ring */

    if (ndelblk < nendblk && wpos + nendblk * bs - nendsmpl < pcmbsize)
        nendblk++;
    if (lppos < nroom)
        nroom += nendsmpl;
    niblk = min32(niblk, nroom / bs);
    niblk = min32(niblk, ndelblk);
    niblk = min32(niblk, nendblk);
    if (b->dp.nch == 2)
        func_00538460(b, niblk);
    else if (b->xdc != 0)
        evoke_pl2(b, niblk);
    else
        evoke_mono(b, niblk);
}

int32_t func_00538510(void *adxb)
{
    evoke_decode(adxb);
    return 0;
}

/* ADXB_EndDecode: account for the frames the ADXPD decoded. A frame holds blknsmpl samples of one channel and ndecblk counts the frames of all
 * channels; a request that reached the trap's block (ndelblk per channel) holds only the samples up to it. The samples that ran past the end of the ring are copied to its start (the ring has an extra area
 * after its end, so a block never wraps). */
static void end_decode(NadxB *b)
{
    int32_t bs = b->dp.blknsmpl, lppos = b->dp.lp_nsmpl;
    int32_t ndelsmpl = bs - 1 - (lppos + bs - 1) % bs;        /* samples of the block holding the trap beyond it */
    int32_t ndelblk = (lppos + bs - 1) / bs;
    int32_t ndecblk = func_0054ce78(b->xpd);
    int32_t nsmpl = ndecblk * bs / b->dp.nch;
    int32_t wpos;

    if (ndecblk >= ndelblk * b->dp.nch)   /* frames count every channel's; the trap's block per channel */
        nsmpl -= ndelsmpl;
    b->total_decsmpl = nsmpl;
    b->total_decdtlen = ndecblk * b->dp.blksize;
    wpos = b->dp.wpos + nsmpl;
    if (wpos >= b->pcmbsize) {
        wpos -= b->pcmbsize;
        if (b->dp.nch == 2 || b->xdc != 0)
            func_00538648(P4_G2H(b->dp.pcmbuf), b->pcmbsize, b->pcmbdist, wpos);
        else
            func_005386b8(P4_G2H(b->dp.pcmbuf), b->pcmbsize, b->pcmbdist, wpos);
    }
}

int32_t func_005386d8(void *adxb)
{
    end_decode(adxb);
    return 0;
}

/* ADXB_ExecOneAdx: one server pass of an ADX decode. */
static void exec_one_adx(NadxB *b)
{
    void *xpd = P4_G2H(b->xpd);

    if (b->stat == 1 && func_0054cd80(P4_H2G(xpd)) == 0) {
        void *(*getwr)(void *, int32_t *, int32_t *, int32_t *) =
            p4_fn_g2h_sig(b->getwrfunc, P4_SIG(4, 0, 1, 1, 1, 1, 0, 0));

        getwr(P4_G2H(b->getwrobj), &b->dp.wpos, &b->dp.nroom, &b->dp.lp_nsmpl);
        evoke_decode(b);
        b->stat = 2;
    }
    if (b->stat != 2)
        return;
    func_0054ce90(P4_H2G(xpd));
    if (func_0054cd80(P4_H2G(xpd)) != 3)
        return;
    if (b->xdc != 0) {
        p3nat_cover("ADXB pass: Pro Logic II expansion");
        /* a Pro Logic II expansion: every sample pair goes through the encoder's hook */
        const NadxPd *pd = (const NadxPd *)xpd;
        void (*hook)(void *, int32_t, void *, void *) = p4_fn_g2h_sig(P4_G32(NADX_ADXB_HOOK_PL2), P4_SIG(4, 0, 1, 0, 1, 1, 0, 0));
        int32_t i, n = pd->ndecblk << 5;

        func_00539818();
        for (i = 0; i < n; i++) {
            int16_t *l = (int16_t *)P4_G2H(pd->obuf_l) + i, *r = (int16_t *)P4_G2H(pd->obuf_r) + i;

            hook(b, *l, l, r);
        }
        func_00539830();
    }
    end_decode(b);
    func_0054ce60(xpd);
    {
        void (*addwr)(void *, int32_t, int32_t) = p4_fn_g2h_sig(b->addwrfunc, P4_SIG(3, 0, 1, 0, 0, 0, 0, 0));

        addwr(P4_G2H(b->addwrobj), b->total_decdtlen, b->total_decsmpl);
    }
    b->stat = 3;
}

int32_t func_00538860(void *adxb)
{
    exec_one_adx(adxb);
    return 0;
}

/* The decode callback: told after every pass how many input bytes and output bytes the decoder went through since the last report. */
static void report_decoded(NadxB *b)
{
    int32_t nbyte = b->total_decdtlen - b->cb_nbyte;
    int32_t outbytes = b->total_decsmpl * b->nch * 2;
    void (*cb)(void *, int32_t, int32_t) = p4_fn_g2h_sig(b->cb_func, P4_SIG(3, 0, 1, 0, 0, 0, 0, 0));

    if (nbyte < 0)
        nbyte += 0x7fffffff;
    cb(P4_G2H(b->cb_obj), nbyte, outbytes);
    b->cb_nbyte = b->total_decdtlen;
}

int32_t func_00538a98(void *adxb)
{
    report_decoded(adxb);
    return ((NadxB *)adxb)->total_decdtlen;
}

/* ADXB_ExecHndl: one server pass of a block decoder, by format. */
int32_t func_005389b0(void *adxb)
{
    NadxB *b = adxb;

    switch (b->fmttype) {
    case FMT_ADX:
        exec_one_adx(b);
        break;
    case FMT_AHX:
        p3nat_cover("ADXB pass: AHX");
        func_00536058(b);
        break;
    case FMT_SPSD:
        func_00538d78(b);
        break;
    case FMT_AIFF:
        func_005369e8(b);
        break;
    case FMT_AU:
        func_00537450(b);
        break;
    case FMT_WAV:
        func_00539760(b);
        break;
    case FMT_AC3:
        func_00535e58(b);
        break;
    default:
        break;
    }
    if (b->cb_func != 0)
        report_decoded(b);
    return (int32_t)b->cb_func;
}
