/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXT, CRI's talk handle (subsystem "adxt", nadx.h): the object that ties one voice together. A handle owns the file stream (ADXSTM)
 * and its input ring (SJRBF `sjf`), the decoder (ADXSJD, which has the block decoder and the ADX decoder below it), one output ring per
 * channel (`sjo`), the renderer voice (ADXRNA) and a load controller (LSC); `used` is set last by Create. The handles are 16 objects of 200
 * bytes in the retail image (0x00787570).
 *
 * Status (`stat`): 0 free/stopped, 1 prepared (waiting for data), 2 decoding header, 3 playing, 4 playing, last data in (decode end), 5 memory
 * input, 6 error (the numbers are the retail ones; only 3, 4 and 5 are tested here). `mode` is the input kind: 2 memory, 4 the file through LSC.
 *
 * The play position is kept two ways (adxt_time_mode, 0x00793B14): by the renderer's sample counter (mode 0) or by vertical-blank counts since
 * the last start (mode 1, 100 position units a blank, corrected from the sample counter when the two differ by more than 60 ms). The float
 * work is the EE's (this file goes through the EE float launcher, cmake/p3/100-port.cmake, p3portee). */
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_ADXT_POOL 0x00787570u      /* adxt_obj[16] */
#define NADX_ADXT_MONO 0x00787560u      /* non-zero: every pan is forced to 0 (ADXT_SetOutputMono) */
#define NADX_ADXT_VSYNC 0x00787568u     /* vertical blanks counted */
#define NADX_ADXT_TIMEMODE 0x00793B14u  /* 0: time from the renderer's sample counter, else from the blank count */
#define NADX_ADXT_GUARD 0x00793B18u     /* ExecServer's step word (non-zero while a pass runs) */
#define NADX_ADXT_SVRFREQ 0x00793B1Cu   /* server calls a second, copied into every new handle */
#define NADX_ADXT_RNALIMIT 0x00793B20u  /* the renderer is stepped a second time while this is below 51 */
#define NADX_ADXT_STOPHOOK 0x00793B2Cu  /* a function word called by Stop before the stream is stopped */
#define NADX_ADXT_RESYNC 0x00793B38u    /* 1: a time mismatch re-reads the position from the sample counter */
#define NADX_ADXT_TIMEUNIT 0x00793B60u  /* position units a second */
#define NADX_ADXT_TIMEDIFF 0x00793B64u  /* the last mismatch, a float in ms (kept for debugging) */
#define NADX_ACSVR_ARG 0x00793F44u      /* the argument ACSSVR_Init gets in 0x0054cfe8 */
#define NADX_MSG 0x007C0000u
#define ADXT_COUNT 16
#define ADXT_SIZE 200

enum { ST_FREE = 0, ST_PLAY = 3, ST_END = 4, ST_MEM = 5, MODE_MEM = 2, MODE_LSC = 4 };

typedef struct {
    int8_t used;         /* 0x00 */
    int8_t stat;         /* 0x01 */
    int8_t mode;         /* 0x02 */
    int8_t maxnch;       /* 0x03 */
    uint32_t sjd;        /* 0x04 ADXSJD */
    uint32_t stm;        /* 0x08 ADXSTM */
    uint32_t rna;        /* 0x0c ADXRNA */
    uint32_t sjf;        /* 0x10 file stream joint */
    uint32_t sji;        /* 0x14 the joint the decoder reads (0: none) */
    uint32_t sjo[2];     /* 0x18 one output joint a channel */
    uint32_t ibuf;       /* 0x20 input ring buffer */
    int32_t ibufsize;    /* 0x24 */
    int32_t ibufxsize;   /* 0x28 */
    uint32_t obuf;       /* 0x2c output rings */
    int32_t obufsize;    /* 0x30 samples */
    int32_t obufstride;  /* 0x34 samples, with the extra area */
    int32_t svrfreq;     /* 0x38 */
    int16_t ibuf_nsct;   /* 0x3c */
    int16_t reload_nsct; /* 0x3e 85% of it */
    int16_t outvol;      /* 0x40 */
    int16_t outpan[2];   /* 0x42 */
    int16_t outbal;      /* 0x46 */
    int32_t maxdecsmpl;  /* 0x48 */
    int32_t lpcnt;       /* 0x4c */
    int32_t lpendmod;    /* 0x50 */
    int32_t x54, x58, x5c;
    int16_t errcode;     /* 0x60 */
    int16_t x62;
    int32_t x64;
    int16_t x68, x6a;
    int8_t lpsw;         /* 0x6c */
    int8_t autorcvr;     /* 0x6d */
    int8_t x6e, x6f;
    int8_t x70, x71;
    int8_t pause;        /* 0x72 */
    int8_t x73;
    uint32_t amp;        /* 0x74 ADXAMP */
    uint32_t sjx[2];     /* 0x78 joints destroyed with the handle */
    uint32_t sjy[2];     /* 0x80 */
    int32_t timeofst;    /* 0x88 */
    int32_t lpendsct;    /* 0x8c */
    int32_t trapnsmpl;   /* 0x90 */
    uint32_t lsc;        /* 0x94 */
    int8_t lnksw;        /* 0x98 */
    uint8_t pad99[3];
    uint32_t timepos;    /* 0x9c position at the last (re)start, in time units */
    int32_t startvsync;  /* 0xa0 the blank count then */
    int32_t decsmpl;     /* 0xa4 */
    int32_t flush_nsmpl; /* 0xa8 */
    int8_t stmstart;     /* 0xac */
    int8_t ainf_sw;      /* 0xad take the file's default volume and pan */
    int16_t rsv4;
    uint32_t wkend;      /* 0xb0 end of the work area (the input ring's last byte + 1) */
    uint32_t stm_fname;  /* 0xb4 */
    uint32_t stm_dir;    /* 0xb8 */
    int32_t stm_ofst;    /* 0xbc */
    int32_t stm_nsct;    /* 0xc0 */
    int32_t lpofst;      /* 0xc4 where the loop restarts, as an input position (SetLpFlg) */
} NadxAdxt;

_Static_assert(sizeof(NadxAdxt) == ADXT_SIZE, "ADXT layout");

#define SJ_DATA 1
#define F_RELOAD_BITS 0x3f599999u /* 0.85f as retail has it: one unit in the last place below the nearest float */

#define CHK(f, off) _Static_assert(offsetof(NadxAdxt, f) == (off), #f)
CHK(rna, 12);
CHK(sji, 20);
CHK(ibuf, 32);
CHK(obuf, 44);
CHK(svrfreq, 56);
CHK(ibuf_nsct, 60);
CHK(outpan, 66);
CHK(lpcnt, 76);
CHK(lpsw, 108);
CHK(x71, 113);
CHK(pause, 114);
CHK(amp, 116);
CHK(sjx, 120);
CHK(sjy, 128);
CHK(timeofst, 136);
CHK(lpendsct, 140);
CHK(lsc, 148);
CHK(timepos, 156);
CHK(startvsync, 160);
CHK(decsmpl, 164);
CHK(flush_nsmpl, 168);
CHK(stmstart, 172);
CHK(ainf_sw, 173);
CHK(wkend, 176);
CHK(lpofst, 196);

extern void func_00539818(void);                                              /* ADXCRS_Lock */
extern void func_00539830(void);                                              /* ADXCRS_Unlock */
extern void func_0053ae08(const char *msg);                                   /* ADXERR_CallErrFunc1 */
extern int32_t func_00562388(void *buf, int32_t bsize, int32_t xsize);        /* SJRBF_Create, a guest word */
extern int32_t func_00545fc8(void *sj, int32_t mode);                         /* ADXSTM_Create, a guest word */
extern void func_005466b8(int32_t stm, int32_t func, int32_t obj);            /* ADXSTM_EntryEosFunc */
extern void func_00546058(void *stm);                                         /* ADXSTM_Destroy */
extern void func_00546270(void *stm);                                         /* ADXSTM_Stop */
extern int32_t func_00541e28(void *sjf, int32_t maxnch, void *sjo);           /* ADXSJD_Create, a guest word */
extern void func_00541fa8(void *sjd);                                         /* ADXSJD_Destroy */
extern int32_t func_00542010(void *sjd, void *sji);                           /* ADXSJD_SetInSj */
extern void func_005420d0(void *sjd);                                         /* ADXSJD_Start */
extern void func_00542100(void *sjd);                                         /* ADXSJD_Stop */
extern void func_00542f00(void);                                              /* ADXSJD_ExecServer */
extern int32_t func_00542f60(int32_t sjd);                                    /* the number of samples the decoder holds */
extern int32_t func_00542f68(int32_t sjd);                                    /* the number of samples it has decoded */
extern int32_t func_00543100(void *sjd);                                      /* sampling rate */
extern int32_t func_00543118(void *sjd, int32_t a, int32_t b, int32_t c);     /* the file's channel count */
extern int32_t func_00543130(void *sjd);                                      /* bits per output sample */
extern int32_t func_00543178(void *sjd, int32_t a, int32_t b, int32_t c);     /* the samples a memory input holds */
extern int32_t func_005431f0(void *sjd);                                      /* loop start offset, bytes */
extern int32_t func_00543238(void *sjd);                                      /* loop end offset, bytes */
extern int32_t func_00543268(void *sjd);                                      /* the file's default volume */
extern int32_t func_005432c0(void *sjd, int32_t ch);                          /* the file's default pan */
extern void *func_005419f8(uint32_t sjo, uint32_t maxnch);                    /* ADXRNA_Create, a host pointer */
extern void func_00541a10(void *rna);                                         /* ADXRNA_Destroy */
extern void func_00541a78(int32_t rna, int32_t sw);                           /* ADXRNA_SetTransSw */
extern void func_00541a90(int32_t rna, int32_t sw);                           /* ADXRNA_SetPlaySw */
extern int32_t func_00541ac0(void *rna);                                      /* ADXRNA_GetTime, the renderer's sample counter */
extern void func_00541b28(void);                                              /* ADXRNA_ExecServer */
extern void func_00541b88(void *rna, int32_t vol);                            /* ADXRNA_SetOutVol */
extern void func_00541ba0(void *rna, int32_t ch, int32_t pan);                /* ADXRNA_SetOutPan */
extern int32_t func_00560db8(void *rna, int32_t sw);
extern void *func_0055d2a0(void *sjf);                                        /* LSC_Create, a host pointer */
extern void func_0055d3f8(int32_t lsc, uint32_t stm);                         /* LSC_EntryStm */
extern void func_0055d3a8(void *lsc);                                         /* LSC_Destroy */
extern void func_0055d668(void *lsc);                                         /* LSC_Stop */
extern void func_005358e0(void *amp);                                         /* ADXAMP_Start */
extern void func_00535888(void *amp);                                         /* ADXAMP_Destroy */
extern void func_00535a80(int32_t amp);                                       /* stops an amplifier */
extern void func_00547fd0(uint32_t adxt, uint32_t a1, uint32_t a2, uint32_t a3);   /* the three hooks run at the start of Destroy */
extern void func_00547ff8(uint32_t adxt, uint32_t a1, uint32_t a2, uint32_t a3);
extern void func_00548020(uint32_t adxt, uint32_t a1, uint32_t a2, uint32_t a3);
extern void func_005497a0(int32_t adxt, uint8_t v);
extern void func_0054a968(int32_t adxt, uint32_t v);                          /* ADXT_SetLnkSw */
extern int32_t func_00548ad0(void);
extern void func_0054c9d8(void *adxt);                                        /* the server's step of one handle */
extern uint32_t func_00534a88(void *svr);                                      /* ACSSVR_Init (acs.c) */

extern int32_t func_005485d8(void *adxt);                                     /* adxt_StopWithoutLsc, below */
extern int32_t func_005489a0(void *adxt, int32_t *ncount, int32_t *tscale);   /* adxt_GetTimeSfreq2, below */
extern int32_t func_00548078(void *adxt);                                     /* adxt_Destroy, below */
extern int32_t func_005486a8(void *adxt);                                     /* adxt_Stop, below */
extern int32_t func_00548b38(void *adxt, int32_t *ncount, int32_t *tscale);   /* adxt_GetTime, below */
extern int32_t func_00549bb0(void *adxt, int32_t ch);                         /* adxt_GetNumSmplObuf, below */

static NadxAdxt *pool(void)
{
    return P4_GPTR(NadxAdxt, NADX_ADXT_POOL);
}

static void fail(uint32_t off)
{
    func_0053ae08((const char *)P4_G2H(NADX_MSG + off));
}

static uint32_t g(const void *p)
{
    return P4_H2G(p);
}

static uint32_t *sjo_at(NadxAdxt *a, int i)
{
    return (uint32_t *)((uint8_t *)a + 24 + 4 * i);
}

static int16_t *outpan_at(NadxAdxt *a, int i)
{
    return (int16_t *)((uint8_t *)a + 66 + 2 * i);
}

static void sj_destroy(uint32_t word)
{
    void *sj = P4_G2H(word);

    ((void (*)(void *))p4_fn_g2h_sig(sj_vt(sj)[3], P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(sj);
}

static int32_t trunc_w(float v)
{
    if (v >= 2147483648.0f)
        return 0x7fffffff;
    if (v <= -2147483648.0f)
        return (int32_t)0x80000000u;
    return (int32_t)v;
}

/* The position (time units) of `nsmpl` samples at `sfreq`: an unsigned conversion made of the signed one. */
static uint32_t position_of(int32_t nsmpl, int32_t sfreq, int32_t unit)
{
    float v = (float)nsmpl;
    float rate = (float)sfreq;
    float scale = (float)unit;

    v = v / rate;
    v = v * scale;
    if (v >= 2147483648.0f) {
        v = v - 2147483648.0f;
        return (uint32_t)trunc_w(v) | 0x80000000u;
    }
    return (uint32_t)trunc_w(v);
}

/* ---------------------------------------------------------------- create and destroy */

/* adxt_Create(maxnch, work, worksize): the first free handle, built in `work` (aligned up to 64 bytes): the output rings first, then the input
 * ring (the rest, a whole number of sectors less 292 bytes) with 36 bytes of extra area. 0 when an argument is wrong, no handle is free or any
 * part cannot be made (the handle is then taken apart again). */
int32_t func_00547c18(int32_t maxnch, void *work, int32_t worksize)
{
    uint32_t wk = P4_H2G(work);
    uint32_t base = (wk + 63) & (uint32_t)-64;
    int32_t size = worksize - (int32_t)(base - wk);
    NadxAdxt *a;
    int32_t i, left, nsct;
    float v;

    if (maxnch < 0 || work == NULL || worksize < 0) {
        p3nat_cover("ADXT Create: bad argument");
        fail(0x2768);
        return 0;
    }
    for (i = 0; i < ADXT_COUNT && pool()[i].used != 0; i++)
        ;
    if (i == ADXT_COUNT) {
        fail(0x2790);
        return 0;
    }
    a = &pool()[i];
    memset(a, 0, ADXT_SIZE);
    a->maxnch = (int8_t)maxnch;
    a->obuf = base;
    left = size - 16576 * maxnch;               /* the output rings: 2 * (8288 * 2 bytes + 36) a channel, plus alignment, as retail sizes them */
    a->ibuf = base + (uint32_t)(16576 * maxnch);
    a->obufsize = 8192;
    a->obufstride = 8288;
    {
        int32_t x = left - 292;

        a->ibufsize = ((x + (x < 0 ? 2047 : 0)) >> 11) << 11;
    }
    a->ibufxsize = 36;
    a->wkend = a->ibuf + (uint32_t)a->ibufsize + 36;
    a->sji = 0;
    a->sjf = (uint32_t)func_00562388(P4_G2H(a->ibuf), a->ibufsize, 36);
    if (a->sjf == 0)
        goto fail_make;
    a->stm = (uint32_t)func_00545fc8(P4_G2H(a->sjf), 0);
    if (a->stm == 0)
        goto fail_make;
    for (i = 0; i < maxnch; i++) {
        uint32_t sj = (uint32_t)func_00562388(P4_G2H(a->obuf + (uint32_t)(2 * a->obufstride * i)), 2 * a->obufsize,
                                              2 * (a->obufstride - a->obufsize));

        *sjo_at(a, i) = sj;
        if (sj == 0)
            goto fail_make;
    }
    a->sjd = (uint32_t)func_00541e28(P4_G2H(a->sjf), maxnch, a->sjo);
    if (a->sjd == 0)
        goto fail_make;
    a->rna = g(func_005419f8(g(a->sjo), (uint32_t)maxnch));
    if (a->rna == 0)
        goto fail_make;
    a->lsc = g(func_0055d2a0(P4_G2H(a->sjf)));
    if (a->lsc == 0)
        goto fail_make;
    func_0055d3f8((int32_t)a->lsc, a->stm);
    func_00539818();
    nsct = a->ibufsize / 2048;
    a->outvol = 0;
    a->ibuf_nsct = (int16_t)nsct;
    a->svrfreq = (int32_t)P4_G32(NADX_ADXT_SVRFREQ);
    {
        uint32_t bits = F_RELOAD_BITS;
        float reload;

        memcpy(&reload, &bits, sizeof reload);
        v = (float)a->ibuf_nsct;
        v = v * reload;
    }
    a->reload_nsct = (int16_t)trunc_w(v);
    for (i = 0; i < maxnch; i++)
        *outpan_at(a, i) = -128; /* every channel: automatic pan */
    a->outbal = 0;
    a->lpsw = 1;
    a->x54 = a->x58 = a->x5c = 0;
    a->errcode = 0;
    a->x64 = 0;
    a->x68 = a->x6a = 0;
    a->autorcvr = 1;
    a->pause = 0;
    a->timeofst = 0;
    func_0054a968((int32_t)g(a), 0);
    func_005497a0((int32_t)g(a), 1);
    a->used = 1;
    func_00539830();
    return (int32_t)g(a);

fail_make:
    p3nat_cover("ADXT Create: a part could not be made");
    func_00548078(a);
    return 0;
}

/* adxt_Destroy(adxt): stop it, then free every part and clear the handle. */
int32_t func_00548078(void *adxt)
{
    NadxAdxt *a = adxt;
    int32_t i, n;

    if (a == NULL) {
        fail(0x27C0);
        return 0;
    }
    func_00547fd0(g(a), 0, 0, 0);
    func_00547ff8(g(a), 0, 0, 0);
    func_00548020(g(a), 0, 0, 0);
    if (a->used == 1)
        func_005486a8(a);
    if (a->rna != 0) {
        uint32_t rna = a->rna;

        a->rna = 0;
        func_00541a10(P4_G2H(rna));
    }
    if (a->sjd != 0) {
        uint32_t sjd = a->sjd;

        a->sjd = 0;
        func_00541fa8(P4_G2H(sjd));
    }
    if (a->stm != 0) {
        uint32_t stm = a->stm;

        a->stm = 0;
        func_005466b8((int32_t)stm, 0, 0);
        func_00546058(P4_G2H(stm));
    }
    if (a->lsc != 0) {
        uint32_t lsc = a->lsc;

        a->lsc = 0;
        func_0055d3a8(P4_G2H(lsc));
    }
    func_00539818();
    if (a->sjf != 0) {
        uint32_t sjf = a->sjf;

        a->sjf = 0;
        sj_destroy(sjf);
    }
    n = a->maxnch;
    for (i = 0; i < n; i++) {
        uint32_t *o = sjo_at(a, i), *x = &a->sjx[0] + i, *y = &a->sjy[0] + i;

        if (*o != 0) {
            uint32_t sj = *o;

            *o = 0;
            sj_destroy(sj);
        }
        if (*x != 0) {
            uint32_t sj = *x;

            *x = 0;
            sj_destroy(sj);
        }
        if (*y != 0) {
            uint32_t sj = *y;

            *y = 0;
            sj_destroy(sj);
        }
    }
    if (a->amp != 0) {
        uint32_t amp = a->amp;

        a->amp = 0;
        func_00535888(P4_G2H(amp));
    }
    memset(a, 0, ADXT_SIZE);
    a->used = 0;
    func_00539830();
    return 0;
}

/* ---------------------------------------------------------------- input and stop */

/* The decoder's input is `sji` from now on: the output rings are emptied, the position and counters restart, an amplifier starts. */
int32_t func_00548318(void *adxt, void *sji)
{
    NadxAdxt *a = adxt;
    int32_t i;

    for (i = 0; i < a->maxnch; i++) {
        void *sjo = P4_G2H(*sjo_at(a, i));

        sj_reset(sjo);
    }
    func_00542010(P4_G2H(a->sjd), sji);
    a->sji = g(sji);
    func_005420d0(P4_G2H(a->sjd));
    a->stat = 1;
    a->trapnsmpl = -1;
    a->lpendsct = 0x7fffffff;
    a->lpcnt = 0;
    a->x71 = 0;
    a->timepos = 0;
    a->decsmpl = 0;
    a->lpofst = 0;
    a->startvsync = (int32_t)P4_G32(NADX_ADXT_VSYNC);
    if (a->amp != 0)
        func_005358e0(P4_G2H(a->amp));
    return 0;
}

/* Stop without touching the load controller: renderer off, decoder stopped, a memory input's joint and the amplifier released. */
int32_t func_005485d8(void *adxt)
{
    NadxAdxt *a = adxt;

    func_00539818();
    func_00541a78((int32_t)a->rna, 0);
    func_00541a90((int32_t)a->rna, 0);
    func_00560db8(P4_G2H(a->rna), 1);
    func_00542100(P4_G2H(a->sjd));
    if (a->mode == MODE_MEM && a->sji != 0) {
        uint32_t sji = a->sji;

        p3nat_cover("ADXT Stop: a memory input's joint released");
        a->sji = 0;
        sj_destroy(sji);
    }
    if (a->amp != 0)
        func_00535a80((int32_t)a->amp);
    a->ainf_sw = 0;
    a->stmstart = 0;
    a->sji = 0;
    a->stat = ST_FREE;
    func_00539830();
    return 0;
}

/* adxt_Stop(adxt): the stop hook, the stream, for the file mode the load controller and its joint, then the rest. */
int32_t func_005486a8(void *adxt)
{
    NadxAdxt *a = adxt;
    uint32_t hook;

    if (a == NULL) {
        fail(0x2810);
        return 0;
    }
    hook = P4_G32(NADX_ADXT_STOPHOOK);
    if (hook != 0) {
        p3nat_cover("ADXT Stop: the stop hook ran");
        func_00542100(P4_G2H(a->sjd));
        ((void (*)(int32_t))p4_fn_g2h_sig(hook, P4_SIG(1, 0, 0, 0, 0, 0, 0, 0)))((int32_t)g(a));
    }
    if (a->stm != 0)
        func_00546270(P4_G2H(a->stm));
    if (a->mode == MODE_LSC) {
        p3nat_cover("ADXT Stop: file mode through LSC");
        func_0055d668(P4_G2H(a->lsc));
        if (a->sji != 0)
            sj_reset(P4_G2H(a->sji));
    }
    return func_005485d8(a);
}

/* ---------------------------------------------------------------- the play position */

/* The position and its time unit from the renderer's sample counter (the blank count plays no part here). The file's time offset is added and
 * a negative result becomes 0. Returns the offset. */
int32_t func_005489a0(void *adxt, int32_t *ncount, int32_t *tscale)
{
    NadxAdxt *a = adxt;
    void *sjd = P4_G2H(a->sjd);
    uint8_t stat = (uint8_t)a->stat;
    int32_t n;

    if ((uint8_t)(stat - 3) < 2) {
        int32_t decoded, rna_count, held;

        *tscale = func_00543100(sjd);
        decoded = func_00542f68((int32_t)a->sjd);
        rna_count = func_00541ac0(P4_G2H(a->rna));
        held = func_00549bb0(a, 0);
        n = decoded - (rna_count - a->flush_nsmpl + held) + a->decsmpl;
        *ncount = n;
    } else if (a->stat == ST_MEM) {
        int32_t bps;

        p3nat_cover("ADXT GetTimeSfreq2: memory input");
        *ncount = func_00543178(sjd, 0, 0, 0);
        *tscale = func_00543100(sjd);
        bps = func_00543130(sjd);
        if (bps == 0)
            __builtin_trap();
        *ncount = *ncount * (16 / bps);
        *ncount = *ncount + a->decsmpl;
    } else {
        *ncount = 0;
        *tscale = 1;
    }
    n = *ncount + a->timeofst;
    *ncount = n < 0 ? 0 : n;
    return a->timeofst;
}

/* ADXT_GetTime(adxt, &ncount, &tscale): the position in `tscale` units a second. In time mode 0 it is the renderer's; otherwise it counts the
 * vertical blanks since the last start (100 units a blank) and compares with the renderer's: a mismatch above 60 ms makes the blank count restart
 * from the renderer's position when adxt_resync is 1. */
int32_t func_00548b38(void *adxt, int32_t *ncount, int32_t *tscale)
{
    NadxAdxt *a = adxt;
    int32_t smp[2];
    uint8_t stat;

    if (a == NULL || ncount == NULL || tscale == NULL) {
        fail(0x2860);
        return 0;
    }
    if (P4_G32(NADX_ADXT_TIMEMODE) == 0)
        return func_005489a0(a, ncount, tscale);
    p3nat_cover("ADXT GetTime: blank-count time mode");
    P4_GF32(NADX_ADXT_TIMEDIFF) = 0.0f;
    stat = (uint8_t)a->stat;
    if ((uint8_t)(stat - 3) < 2) {
        int32_t unit;
        float cnt, got, rate, per, diff;

        if (a->pause == 0)
            *ncount = (int32_t)(a->timepos + 100u * (uint32_t)((int32_t)P4_G32(NADX_ADXT_VSYNC) - a->startvsync));
        else
            *ncount = (int32_t)a->timepos;
        func_005489a0(a, &smp[0], &smp[1]);
        unit = (int32_t)P4_G32(NADX_ADXT_TIMEUNIT);
        cnt = (float)*ncount;
        got = (float)smp[0];
        rate = (float)smp[1];
        per = (float)unit;
        got = got / rate;
        cnt = cnt / per;
        got = got - cnt;
        diff = got * 1000.0f;
        P4_GF32(NADX_ADXT_TIMEDIFF) = diff;
        if (60.0f < diff || diff < -60.0f) {
            p3nat_cover("ADXT GetTime: the two clocks differ by more than 60 ms");
            if (P4_G32(NADX_ADXT_RESYNC) == 1) {
                uint32_t mode = P4_G32(NADX_ADXT_TIMEMODE);

                P4_G32(NADX_ADXT_TIMEMODE) = 0;
                func_00548b38(a, &smp[0], &smp[1]);
                P4_G32(NADX_ADXT_TIMEMODE) = mode;
                func_00548ad0();
                unit = (int32_t)P4_G32(NADX_ADXT_TIMEUNIT);
            }
            a->timepos = position_of(smp[0], smp[1], unit);
            a->startvsync = (int32_t)P4_G32(NADX_ADXT_VSYNC);
        }
    } else if (a->stat == ST_MEM) {
        void *sjd = P4_G2H(a->sjd);
        int32_t bps, n;
        float v, rate, per;

        p3nat_cover("ADXT GetTime: memory input");
        smp[0] = func_00543178(sjd, 0, 0, 0);
        smp[1] = func_00543100(sjd);
        bps = func_00543130(sjd);
        if (bps == 0)
            __builtin_trap();
        smp[0] = smp[0] * (16 / bps);
        v = (float)smp[0];
        rate = (float)smp[1];
        per = (float)(int32_t)P4_G32(NADX_ADXT_TIMEUNIT);
        v = v / rate;
        v = v * per;
        n = trunc_w(v);
        *ncount = n + (int32_t)(a->timepos + 1u);
    } else {
        *ncount = 0;
    }
    *ncount += a->timeofst;
    *tscale = (int32_t)P4_G32(NADX_ADXT_TIMEUNIT);
    return *tscale;
}

/* ADXT_Pause: the renderer's play switch follows (resuming restarts the blank count); the position is first brought up to date. */
int32_t func_0054a400(void *adxt, int32_t sw)
{
    NadxAdxt *a = adxt;
    uint8_t stat;
    int32_t smp[2];

    if (a == NULL) {
        fail(0x2DE0);
        return 0;
    }
    stat = (uint8_t)a->stat;
    if (sw == a->pause)
        return 0;
    func_00539818();
    p3nat_cover("ADXT Pause: the switch changed");
    a->pause = (int8_t)sw;
    if ((uint8_t)(stat - 3) < 2) {
        uint32_t mode;

        if (sw == 1) {
            func_00541a90((int32_t)a->rna, 0);
        } else {
            func_00541a90((int32_t)a->rna, 1);
            a->startvsync = (int32_t)P4_G32(NADX_ADXT_VSYNC);
        }
        mode = P4_G32(NADX_ADXT_TIMEMODE);
        P4_G32(NADX_ADXT_TIMEMODE) = 0;
        func_00548b38(a, &smp[0], &smp[1]);
        a->timepos = position_of(smp[0], smp[1], (int32_t)P4_G32(NADX_ADXT_TIMEUNIT));
        P4_G32(NADX_ADXT_TIMEMODE) = mode;
    }
    func_00539830();
    return 0;
}

/* The samples waiting in output joint `ch` (the joint holds 16-bit samples). */
int32_t func_00549bb0(void *adxt, int32_t ch)
{
    NadxAdxt *a = adxt;
    uint32_t sjo;
    int32_t n;

    if (a == NULL || ch < 0) {
        fail(0x2BB8);
        return -1;
    }
    sjo = *sjo_at(a, ch);
    if (sjo == 0)
        return 0;
    n = sj_num(P4_G2H(sjo), SJ_DATA);
    return (n + (int32_t)((uint32_t)n >> 31)) >> 1;
}

/* ---------------------------------------------------------------- volume, pan, loop */

/* adxt_SetOutPan(adxt, ch, pan): the stored pan is the caller's; the renderer gets it plus the file's default pan (a stream with ainf_sw), 0 in
 * mono mode, and for the automatic pan (-128) of a stereo file left -15 / right +15. */
void func_005491b0(void *adxt, int32_t ch, int32_t pan)
{
    NadxAdxt *a = adxt;
    int32_t def = 0, eff;

    if (a == NULL) {
        fail(0x2978);
        return;
    }
    if (a->ainf_sw == 1) {
        def = func_005432c0(P4_G2H(a->sjd), ch);
        if (def == -128)
            def = 0;
    }
    if (def != 0)
        p3nat_cover("ADXT SetOutPan: the file's default pan");
    if (P4_G32(NADX_ADXT_MONO) != 0) {
        p3nat_cover("ADXT SetOutPan: mono output");
        eff = 0;
    } else if (pan != -128) {
        eff = pan + def;
    } else {
        p3nat_cover("ADXT SetOutPan: automatic pan");
        eff = func_00543118(P4_G2H(a->sjd), 0, 0, 0) == 2 ? (ch != 0 ? 15 : -15) : 0;
        eff += def;
    }
    *outpan_at(a, ch) = (int16_t)pan;
    if (ch < a->maxnch)
        func_00541ba0(P4_G2H(a->rna), ch, eff);
    else
        fail(0x29A8);
}

/* adxt_SetOutVol(adxt, vol): the renderer's volume is the stored one plus the file's default. */
void func_005494c0(void *adxt, int32_t vol)
{
    NadxAdxt *a = adxt;
    int32_t def = 0;

    if (a == NULL) {
        fail(0x2A68);
        return;
    }
    a->outvol = (int16_t)vol;
    if (a->ainf_sw == 1) {
        p3nat_cover("ADXT SetOutVol: the file's default volume");
        def = func_00543268(P4_G2H(a->sjd));
    }
    func_00541b88(P4_G2H(a->rna), a->outvol + def);
}

/* ADXT_SetLpFlg: the loop switch; and the input position the loop restarts from, in bytes (the data now in the input joint and the decoder, the
 * loop span scaled by whole loops, the sector-aligned loop start). */
void func_0054a178(void *adxt, int32_t sw)
{
    NadxAdxt *a = adxt;
    int32_t held = 0, start, end, span, in;

    if (a == NULL) {
        fail(0x2D10);
        return;
    }
    a->lpsw = (int8_t)sw;
    if (a->sji != 0)
        held = sj_num(P4_G2H(a->sji), SJ_DATA);
    held += func_00542f60((int32_t)a->sjd);
    start = func_005431f0(P4_G2H(a->sjd));
    start = ((start + (start + 2047 < 0 ? 4094 : 2047)) >> 11) << 11;
    end = func_00543238(P4_G2H(a->sjd));
    end = ((end + (end + 2047 < 0 ? 4094 : 2047)) >> 11) << 11;
    span = end - start;
    in = held - start;
    if (span > 0) {
        p3nat_cover("ADXT SetLpFlg: a loop span");
        a->lpofst = in / span * span + start;
    }
    else
        a->lpofst = 0;
}

/* ---------------------------------------------------------------- the server */

/* One pass of the ADXT server: the decoder server, every used handle's step, then the renderer (twice while the limit word is under 51). A pass
 * that finds another one running leaves; the step word shows where a pass is. */
void func_00549ec8(void)
{
    NadxAdxt *p = pool();
    int i;

    func_00539818();
    if (P4_G32(NADX_ADXT_GUARD) != 0) {
        func_00539830();
        return;
    }
    P4_G32(NADX_ADXT_GUARD) = 1;
    func_00539830();
    func_00539818();
    func_00542f00();
    P4_G32(NADX_ADXT_GUARD) = 2;
    for (i = 0; i < ADXT_COUNT; i++)
        if (p[i].used == 1)
            func_0054c9d8(&p[i]);
    P4_G32(NADX_ADXT_GUARD) = 3;
    func_00541b28();
    if ((int32_t)P4_G32(NADX_ADXT_RNALIMIT) < 51) {
        p3nat_cover("ADXT ExecServer: second renderer pass");
        func_00541b28();
    }
    P4_G32(NADX_ADXT_GUARD) = 0;
    func_00539830();
}

/* ACSSVR_Init with its argument from the data image. */
int32_t func_0054cfe8(void)
{
    return (int32_t)func_00534a88(P4_G2H(P4_G32(NADX_ACSVR_ARG)));
}
