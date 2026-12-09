/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXSJD, CRI's stream-joint decoder (subsystem "dec", nadx.h): the object that reads an ADX stream from an input stream joint (SJ),
 * decodes it through its block decoder (ADXB, nadx_b.c) into one output joint per channel, and tells its owner (an ADXT handle) when the
 * trap sample count it was asked to watch is reached or the stream has ended.
 *
 * Joints have two lines: line 0 (SJ_LINE_FREE) holds buffer space that may be filled, line 1 (SJ_LINE_DATA) holds data waiting to be read; a
 * chunk is taken from one line (GetChunk) and either returned to it (UngetChunk) or put on the other (PutChunk). The decoder's server pass
 * (ExecHndl) is by state: 1 reads the stream header and sizes the block decoder, 2 decodes, 3 is the end, 4 an error.
 *
 *   header (decode_prep)      skip the zero bytes in front of the header (an odd number is an error), let ADXB read it, hand the header's
 *                             bytes back to the free line and go to state 2; a header that is not complete yet waits for more input
 *   start of a pass           fire the trap when the sample count it watches is reached; an ADX footer ends the stream (state 3), and with
 *                             the link switch on the zero padding behind it is skipped so that a following file can start; a pass needs a
 *                             whole block of output room; the input chunk held for the pass goes to the block decoder
 *   end of a pass             the bytes the decoder took go back to the free line, the samples it wrote (less those beyond the end of the
 *                             stream) to the data line of every output joint, and the counters advance
 *   padding and discarding    silence is inserted in front of the output (pad_nsmpl) and decoded samples are dropped (skip_nsmpl), a
 *                             little at a time, before and after each pass
 * The input chunk and the output chunks of a pass are kept in the object (cki, cko) between the start and the end of the pass. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"
#include "nadx_obj.h"

#define SJ_FREE 0
#define SJ_DATA 1

enum { SJD_IDLE = 0, SJD_HEADER = 1, SJD_DECODE = 2, SJD_END = 3, SJD_ERROR = 4 };

#define NADX_ADXSJD_INITCNT 0x0078FF90u   /* ADXSJD_Init nesting count */
#define NADX_ADXSJD_PL2HOOK 0x0078FF94u   /* a guest code word: told the sampling rate when a Pro Logic II expansion starts */

extern void SJ_SplitChunk(Ck *src, int32_t nbyte, Ck *a, Ck *b);
extern void func_0053ae60(const char *what, const char *why);
extern int32_t func_0053a358(uint32_t ibuf, int32_t ibuflen, void *dlen);  /* ADX_DecodeFooter */
extern int32_t func_00537780(void);                                      /* header errors quiet? */
extern void *func_00521408(void *dst, int32_t c, int32_t n);          /* memset */
extern void *func_00521250(void *dst, const void *src, int32_t n);      /* memcpy */

extern int32_t func_00537f30(void *adxb);   /* ADXB_GetFormat */
extern int32_t func_00537f38(void *adxb);   /* ADXB_GetSfreq */
extern int32_t func_00537f40(void *adxb);   /* ADXB_GetNumChan */
extern int32_t func_00537fd8(uint32_t adxb);   /* ADXB_GetBlkSmpl */
extern int32_t func_00537fe8(uint32_t adxb);   /* ADXB_GetTotalNumSmpl */
extern int32_t func_005382c0(uint32_t adxb);   /* ADXB_GetStat */
extern int32_t func_005382c8(void *adxb, void *ibuf, int32_t len);   /* ADXB_EntryData */
extern int32_t func_00538348(void *adxb);   /* ADXB_Start */
extern int32_t func_005383a8(void *adxb);   /* ADXB_Reset */
extern int32_t func_005383e8(uint32_t adxb);   /* ADXB_GetDecDtLen */
extern int32_t func_005383f0(uint32_t adxb);   /* ADXB_GetDecNumSmpl */
extern int32_t func_005389b0(void *adxb);   /* ADXB_ExecHndl */
extern int32_t func_00537d90(void *adxb, void *ibuf, int32_t len);   /* ADXB_DecodeHeader */
extern int32_t func_00537cf0(void *adxb);   /* ADXB_SetDefPrm */
extern uint32_t func_00537890(int32_t maxnch, void *obuf, int32_t bsize, int32_t bdist);   /* ADXB_Create */
extern void func_00537f08(uint32_t adxb, uint32_t fn, uint32_t obj);   /* ADXB_EntryGetWrFunc */
extern void func_00535fc0(void *adxb, void *sj);   /* ADXB_SetAhxInSj */
extern void func_00535dd8(void *adxb, void *sj);   /* the same for the Dolby decoder */
extern void func_00537790(void);   /* ADXB_Init */
int32_t func_00541de8(void *sjd);   /* adxsjd_clear, defined below */
extern int32_t func_00542a88(void *sjd);   /* adxsjd_rawexec_end */
extern uint32_t func_00562de0(uint32_t sjrbf);   /* SJRBF_GetBufPtr */
extern int32_t func_00562de8(uint32_t sjrbf);   /* SJRBF_GetBufSize */
extern int32_t func_00562df0(uint32_t sjrbf);   /* SJRBF_GetXtrSize */
extern void func_00539818(void);   /* ADXCRS_Lock */
extern void func_00539830(void);   /* ADXCRS_Unlock */

static NadxSjd *sjd_pool(void)
{
    return P4_GPTR(NadxSjd, NADX_ADXSJD_POOL);
}

static void *sj_of(uint32_t word)
{
    return P4_G2H(word);
}

/* ---------------------------------------------------------------- creation and accessors */

/* adxsjd_clear: the counters of a stream that has not started. */
int32_t func_00541de8(void *sjd_)
{
    NadxSjd *s = sjd_;

    s->dtrpsmpl = -1;
    s->maxdecsmpl = 0x7fffffff;
    s->skip_nsmpl = 0;
    s->hdrlen = 0;
    s->total_decsmpl = 0;
    s->total_decdtlen = 0;
    s->decpos = 0;
    s->dtrpcnt = 0;
    s->dtrpdtlen = 0;
    s->empty_end = 0;
    s->pad_nsmpl = 0;
    return 0x7fffffff;
}

/* ADXSJD_Init: the first caller clears the pool and the block decoders; later callers only count. */
int32_t func_00541d48(void)
{
    if (P4_G32(NADX_ADXSJD_INITCNT) == 0) {
        func_00537790();
        memset(sjd_pool(), 0, NADX_POOL * sizeof(NadxSjd));
    }
    return (int32_t)++P4_G32(NADX_ADXSJD_INITCNT);
}

/* ADXSJD_Create(sji, maxnch, sjo): the first free decoder over the input joint sji and one output ring joint per channel (sjo[0]'s buffer
 * is the block decoder's output ring); 0 when none is free or no block decoder. The decoder asks this object where to write (adxsjd_get_wr). */
int32_t func_00541e28(void *sji, int32_t maxnch, void *sjo)
{
    NadxSjd *pool = sjd_pool(), *s;
    const uint32_t *outs = sjo;
    void *ring = P4_G2H(outs[0]);
    void *adxb;
    int32_t bsize, xtr, i;

    for (i = 0; i < NADX_POOL && pool[i].used != 0; i++)
        ;
    if (i == NADX_POOL)
        return 0;
    s = &pool[i];
    bsize = func_00562de8(P4_H2G(ring)) / 2;
    xtr = func_00562df0(P4_H2G(ring)) / 2;
    adxb = P4_G2H(func_00537890(maxnch, P4_G2H(func_00562de0(P4_H2G(ring))), bsize, bsize + xtr));
    s->adxb = P4_H2G(adxb);
    if (adxb == NULL)
        return 0;
    {
        extern void p3n_adxsjd_get_wr(void) __asm__("func_00542438");

        func_00537f08(P4_H2G(adxb), p4_fn_h2g_sig((const void *)p3n_adxsjd_get_wr, "ppppp"), P4_H2G(s));
    }
    s->sji = P4_H2G(sji);
    s->maxnch = (int8_t)maxnch;
    for (i = 0; i < maxnch; i++)
        s->sjo[i] = outs[i];
    s->stat = SJD_IDLE;
    func_00541de8(s);
    s->dtrpfunc = 0;
    s->dtrpobj = 0;
    s->dfltfunc = 0;
    s->dfltobj = 0;
    s->used = 1;
    return (int32_t)P4_H2G(s);
}

/* ADXSJD_SetInSj: a new input joint (the block decoders that read their input themselves are told too). */
int32_t func_00542010(void *sjd_, void *sj)
{
    NadxSjd *s = sjd_;

    s->sji = P4_H2G(sj);
    func_00535fc0(P4_G2H(s->adxb), sj);
    func_00535dd8(P4_G2H(s->adxb), sj);
    return 0;
}

/* The accessors that forward to the block decoder. */
#define FORWARD(addr, target) \
    int32_t func_##addr(void *sjd_) \
    { \
        return target(((NadxSjd *)sjd_)->adxb); \
    }
/* (the same for a target whose row takes the block decoder as a host pointer: the decomp's typed C) */
#define FORWARD_P(addr, target) \
    int32_t func_##addr(void *sjd_) \
    { \
        return target(P4_G2H(((NadxSjd *)sjd_)->adxb)); \
    }
extern int16_t func_00538000(uint32_t adxb);   /* decomp leaf: s16 */
extern int32_t func_00538008(uint32_t adxb);   /* ADXB_GetLpStartPos */
extern int32_t func_00538028(uint32_t adxb);
extern int32_t func_00538030(uint32_t adxb);
extern int32_t func_005380a0(void *adxb);   /* ADXB_RestoreSnapshot */
FORWARD_P(00543100, func_00537f38)   /* ADXSJD_GetSfreq */
FORWARD(00543148, func_00537fd8)   /* ADXSJD_GetBlkSmpl */
FORWARD(005431a8, func_00538000)   /* the loop count (or its instruction samples) */
FORWARD(005431d8, func_00538008)   /* ADXSJD_GetLpStartPos */
FORWARD(00543220, func_00538028)   /* the loop end position */
FORWARD(00543238, func_00538030)   /* the loop end offset */
FORWARD_P(005433c0, func_005380a0)   /* ADXSJD_RestoreSnapshot */

/* ---------------------------------------------------------------- a pass of the decoder */

static void put_back(NadxSjd *s, int32_t line, Ck *ck)
{
    sj_unget(sj_of(s->sji), line, ck);
}

static uint32_t be16(const uint8_t *p)
{
    return (uint32_t)p[0] << 8 | p[1];
}

/* ADXSJD state 1: read the stream header. */
static void decode_prep(NadxSjd *s)
{
    void *sji = sj_of(s->sji), *adxb = P4_G2H(s->adxb);
    Ck ck, head;
    const uint8_t *data;
    int32_t skip = 0, len, fmt;

    sj_get(sji, SJ_DATA, 0xc800, &ck);
    data = P4_G2H(ck.data);
    if (ck.len > 0 && data[0] == 0) {
        for (skip = 1; skip < ck.len && data[skip] == 0; skip++)
            ;
    }
    if (skip & 1) {
        /* zero padding comes in pairs: the header's 0x80 0x00 would sit at an odd offset */
        sj_unget(sji, SJ_DATA, &ck);
        if (func_00537780() == 0)
            func_0053ae60((const char *)P4_G2H(0x007C25C0u), (const char *)P4_G2H(0x007C25E0u));
        s->stat = SJD_ERROR;
        return;
    }
    SJ_SplitChunk(&ck, skip, &head, &ck);
    sj_put(sji, SJ_FREE, &head);
    if (ck.len < 16) {
        sj_unget(sji, SJ_DATA, &ck);
        return;
    }
    len = func_00537d90(adxb, P4_G2H(ck.data), ck.len);
    if (len == 0 || ck.len < len) {
        sj_unget(sji, SJ_DATA, &ck);
        return;
    }
    if (len >= 0) {
        s->hdrlen = len;
    } else if (((NadxB *)adxb)->rsv9a != 0) {
        /* no header: a raw stream in the format the decoder was told to expect */
        len = 0;
        func_00537cf0(adxb);
        s->hdrlen = 0;
    } else {
        sj_unget(sji, SJ_DATA, &ck);
        if (func_00537780() == 0)
            func_0053ae60((const char *)P4_G2H(0x007C2600u), (const char *)P4_G2H(0x007C2620u));
        s->stat = SJD_ERROR;
        return;
    }
    fmt = func_00537f30(adxb);
    if (fmt == 4) /* AU */
        s->empty_end = 1;
    if (fmt == 2)
        func_00521250(s->spsdinfo, P4_G2H(ck.data), ck.len > 64 ? 64 : ck.len);
    fmt = func_00537f30(adxb);
    if ((uint32_t)(fmt - 10) < 3 || fmt == 20 || fmt == 15) {
        /* AHX, AC3 and their relatives read their input joint themselves: the header stays in it */
        sj_unget(sji, SJ_DATA, &ck);
    } else {
        Ck rest;

        SJ_SplitChunk(&ck, len, &ck, &rest);
        sj_put(sji, SJ_FREE, &ck);
        sj_unget(sji, SJ_DATA, &rest);
    }
    if (((NadxB *)adxb)->xdc != 0 && P4_G32(NADX_ADXSJD_PL2HOOK) != 0) {
        void (*hook)(void *, int32_t) = p4_fn_g2h_sig(P4_G32(NADX_ADXSJD_PL2HOOK), P4_SIG(2, 0, 1, 0, 0, 0, 0, 0));

        hook(adxb, ((NadxB *)adxb)->sfreq);
    }
    s->stat = SJD_DECODE;
}

int32_t func_00542130(void *sjd_)
{
    decode_prep(sjd_);
    return 0;
}

/* Where a pass starts: the trap, the end of the stream, the output room, the input chunk. */
static void decexec_start(NadxSjd *s)
{
    void *adxb = P4_G2H(s->adxb), *sji = sj_of(s->sji);
    Ck rest;
    int32_t fmt;

    if (s->dtrpsmpl >= 0 && s->dtrpcnt >= s->dtrpsmpl && s->dtrpfunc != 0) {
        p3nat_cover("ADXSJD pass: trap");
        void (*trap)(void *) = p4_fn_g2h_sig(s->dtrpfunc, P4_SIG(1, 0, 1, 0, 0, 0, 0, 0));

        trap(P4_G2H(s->dtrpobj));
    }
    if (s->empty_end == 1 && sj_num(sji, SJ_DATA) == 0) {
        p3nat_cover("ADXSJD pass: empty end");
        s->stat = SJD_END;
        return;
    }
    sj_get(sji, SJ_DATA, 0x7fffffff, &s->cki);
    if (func_00537f30(adxb) == 0 && s->cki.len >= 4 && be16(P4_G2H(s->cki.data)) == 0x8001) {
        /* the footer: the stream is over. With the link switch on, the padding behind it is skipped to find the next file. */
        int16_t flen;

        p3nat_cover("ADXSJD pass: footer");
        s->stat = SJD_END;
        if (func_0053a358(s->cki.data, s->cki.len, &flen) == 0) {
            if (s->cki.len < flen) {
                sj_unget(sji, SJ_DATA, &s->cki);
                return;
            }
            SJ_SplitChunk(&s->cki, flen, &s->cki, &rest);
            sj_put(sji, SJ_FREE, &s->cki);
            sj_unget(sji, SJ_DATA, &rest);
        }
        while (s->lnksw != 0) {
            Ck pad;

            p3nat_cover("ADXSJD pass: link padding skip");
            int32_t n, i;

            sj_get(sji, SJ_DATA, 0x7fffffff, &s->cki);
            n = s->cki.len;
            if (n == 0)
                return;
            i = 0;
            if (n > 0 && ((const uint8_t *)P4_G2H(s->cki.data))[0] == 0) {
                for (i = 1; i < n && ((const uint8_t *)P4_G2H(s->cki.data))[i] == 0; i++)
                    ;
            }
            SJ_SplitChunk(&s->cki, i, &pad, &rest);
            sj_put(sji, SJ_FREE, &pad);
            sj_unget(sji, SJ_DATA, &rest);
            if (i < n && n > 0)
                return;   /* a byte that is not padding: the next file starts here */
        }
        return;
    }
    if (!(s->decpos < ((NadxB *)adxb)->total_nsmpl)) {
        s->stat = SJD_END;
        sj_unget(sji, SJ_DATA, &s->cki);
        return;
    }
    if (sj_num(sj_of(s->sjo[0]), SJ_FREE) / 2 < ((NadxB *)adxb)->blknsmpl) {
        sj_unget(sji, SJ_DATA, &s->cki);   /* not a whole block of room */
        return;
    }
    fmt = func_00537f30(adxb);
    if (fmt == 10 || func_00537f30(adxb) == 15)
        sj_unget(sji, SJ_DATA, &s->cki);   /* AHX and AC3 take their input from the joint themselves */
    func_005382c8(adxb, P4_G2H(s->cki.data), s->cki.len);
    func_00538348(adxb);
}

int32_t func_00542558(void *sjd_)
{
    decexec_start(sjd_);
    return 0;
}

/* Where a pass ends: give the input the decoder took back to the free line (the rest of the chunk to the data line) and the samples it wrote
 * to every output joint's data line; the samples beyond the stream's last one are not delivered. */
static void decexec_end(NadxSjd *s)
{
    NadxB *adxb = P4_G2H(s->adxb);
    void *sji = sj_of(s->sji);
    int32_t total = func_00537fe8(P4_H2G(adxb)), dlen = func_005383e8(P4_H2G(adxb)), nsmpl = func_005383f0(P4_H2G(adxb));
    int32_t i, nch;
    Ck ck, rest;

    if (total - s->decpos < nsmpl)
        nsmpl = total - s->decpos;
    SJ_SplitChunk(&s->cki, dlen, &ck, &rest);
    sj_put(sji, SJ_FREE, &ck);
    sj_unget(sji, SJ_DATA, &rest);
    nch = func_00537f40(adxb);
    for (i = 0; i < nch; i++) {
        void *sjo = sj_of(s->sjo[i]);

        SJ_SplitChunk(&s->cko[i], nsmpl * 2, &ck, &rest);
        if (s->dfltfunc != 0) {
            void (*flt)(void *, int32_t, void *, int32_t) = p4_fn_g2h_sig(s->dfltfunc, P4_SIG(4, 0, 1, 0, 1, 0, 0, 0));

            flt(P4_G2H(s->dfltobj), i, P4_G2H(ck.data), ck.len);
        }
        sj_put(sjo, SJ_DATA, &ck);
        sj_unget(sjo, SJ_FREE, &rest);
    }
    s->total_decsmpl += nsmpl;
    s->total_decdtlen += dlen;
    s->decpos += nsmpl;
    s->dtrpcnt += nsmpl;
    s->dtrpdtlen += dlen;
    func_005383a8(adxb);
}

int32_t func_005428c0(void *sjd_)
{
    decexec_end(sjd_);
    return 0;
}

/* ADXSJD state 2: start a pass when the block decoder is idle, run it, finish it when it is done. For the formats whose decoders read their
 * joint themselves the pass's accounting is the raw one. */
static void decode_exec(NadxSjd *s)
{
    void *adxb = P4_G2H(s->adxb);
    int32_t fmt;

    if (func_005382c0(P4_H2G(adxb)) == 0)
        decexec_start(s);
    func_005389b0(adxb);
    if (func_005382c0(P4_H2G(adxb)) == 3)
        decexec_end(s);
    fmt = ((NadxB *)adxb)->fmttype;
    if (fmt == 10 || fmt == 20 || fmt == 11 || fmt == 12 || fmt == 15)
        func_00542a88(s);
}

int32_t func_00542b18(void *sjd_)
{
    decode_exec(sjd_);
    return 0;
}

/* Silence in front of the output (line = free, zero = 1), or samples dropped from it (line = data): up to `want` samples, as many as every
 * channel has room (or data) for. Returns the number of samples handled. */
static int32_t adjust_output(const NadxSjd *s, int32_t line, int32_t want, int zero)
{
    int32_t n = want * 2, i;
    Ck ck;

    for (i = 0; i < s->maxnch; i++) {
        void *sjo = sj_of(s->sjo[i]);

        sj_get(sjo, line, 0x7fffffff, &ck);
        if (ck.len < n)
            n = ck.len;
        sj_unget(sjo, line, &ck);
    }
    n = n / 2 * 2;
    if (n <= 0)
        return 0;
    for (i = 0; i < s->maxnch; i++) {
        void *sjo = sj_of(s->sjo[i]);

        sj_get(sjo, line, n, &ck);
        if (zero) {
            (void)func_00521408(P4_G2H(ck.data), 0, n);
            sj_put(sjo, SJ_DATA, &ck);
        } else {
            sj_put(sjo, SJ_FREE, &ck);
        }
    }
    return n / 2;
}

/* insert_proc: the silence still owed to the front of the output. */
int32_t func_00542c70(void *sjd_)
{
    NadxSjd *s = sjd_;

    s->pad_nsmpl -= adjust_output(s, SJ_FREE, s->pad_nsmpl, 1);
    return s->pad_nsmpl;
}

/* discard_proc: the decoded samples still to be dropped. */
int32_t func_00542dc0(void *sjd_)
{
    NadxSjd *s = sjd_;

    s->skip_nsmpl -= adjust_output(s, SJ_DATA, s->skip_nsmpl, 0);
    return s->skip_nsmpl;
}

/* ADXSJD_ExecHndl: one server pass of a decoder: owed silence, then the pass of its state, then samples to drop. */
int32_t func_00542bc8(void *sjd_)
{
    NadxSjd *s = sjd_;

    if (s->pad_nsmpl > 0) {
        p3nat_cover("ADXSJD pass: pad silence");
        func_00539818();
        func_00542c70(s);
        func_00539830();
    }
    if (s->stat == SJD_DECODE)
        decode_exec(s);
    else if (s->stat == SJD_HEADER)
        decode_prep(s);
    if (s->skip_nsmpl > 0) {
        p3nat_cover("ADXSJD pass: discard samples");
        func_00539818();
        func_00542dc0(s);
        func_00539830();
    }
    return s->skip_nsmpl;
}
