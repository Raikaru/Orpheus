/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* The CRI decoder objects as they sit in guest memory (retail layout), for the native decode chain (nadx_pd.c, nadx_b.c, nadx_sjd.c).
 *
 * Three pools of 16 objects live in the retail image's data: the ADX decoder (ADXPD, 0x3c bytes), the block decoder (ADXB, 0x104) and the
 * stream-joint decoder (ADXSJD, 0xa8). Every pointer field is a 4-byte guest word (docs/port64.md); these structs are views for code that has
 * already turned an object's guest address into a host pointer with P4_G2H. The layouts come from the retail asm (the translations in overrides/)
 * and agree with the Persona 4 decomp's override_adxt.h for the part both builds share. */
#ifndef P3_NADX_OBJ_H
#define P3_NADX_OBJ_H

#include <stdint.h>

#include "cri_mem.h"
#include "p4pc/gmem.h"

#define NADX_POOL 16

/* Guest addresses of the pools (the decomp's adxpd_obj, adxb_obj and adxsjd_obj). */
#define NADX_ADXPD_POOL 0x00793B80u
#define NADX_ADXPD_ERROR 0x00793B78u   /* adxpd_internal_error */
#define NADX_ADXB_POOL 0x007838F0u
#define NADX_ADXSJD_POOL 0x0078FF98u

/* ADXPD: the ADX decoder. stat: 0 idle, 1 started, 2 running, 3 done. */
typedef struct {
    uint32_t used;     /* 0x00 */
    uint32_t xno;      /* 0x04 index in the pool */
    uint32_t mode;     /* 0x08 */
    uint32_t stat;     /* 0x0c */
    int32_t ndecblk;   /* 0x10 frames decoded by the last run */
    uint32_t nch;      /* 0x14 channels of the pending request: 1 or 2 */
    uint32_t ibuf;     /* 0x18 guest address of the ADX frames */
    int32_t nblk;      /* 0x1c frames to decode */
    uint32_t obuf_l;   /* 0x20 guest address of the left (or only) output */
    uint32_t obuf_r;   /* 0x24 right output */
    int16_t dly[2][2]; /* 0x28 the predictor histories, left then right: newest first */
    int16_t k[2];      /* 0x30 the coefficients (c1, c2) */
    int16_t key;       /* 0x34 the running scale key */
    int16_t smul, sadd; /* 0x36 0x38 its multiplier and addend */
    int16_t pad;       /* 0x3a */
} NadxPd;

_Static_assert(sizeof(NadxPd) == 0x3c, "ADXPD layout");

/* ADXB: the block decoder. stat: 0 idle, 1 requested, 2 decoding, 3 done. The request block `dp` (what the next ADXPD run is sized from) sits at 0x48. */
typedef struct {
    int16_t used;          /* 0x00 */
    int16_t hdcdflag;      /* 0x02 a header has been read */
    uint32_t stat;         /* 0x04 */
    uint32_t xpd;          /* 0x08 the ADXPD, guest address */
    int8_t code;           /* 0x0c coding type of the ADX header (3, 4: ADPCM; 5 and up: AHX) */
    int8_t bps;            /* 0x0d bits per sample */
    int8_t nch;            /* 0x0e */
    int8_t blklen;         /* 0x0f bytes per frame of one channel */
    int32_t blknsmpl;      /* 0x10 samples per frame */
    int32_t sfreq;         /* 0x14 */
    int32_t total_nsmpl;   /* 0x18 */
    int16_t cof;           /* 0x1c low-pass cutoff of the predictor */
    int16_t rsv1e;
    int32_t lp_ins_nsmpl;  /* 0x20 */
    int16_t nloop;         /* 0x24 */
    int16_t lp_type;       /* 0x26 */
    int32_t lp_spos;       /* 0x28 loop start, in samples */
    int32_t lp_sofst;      /* 0x2c and in bytes */
    int32_t lp_epos;       /* 0x30 loop end */
    int32_t lp_eofst;      /* 0x34 */
    int32_t maxnch;        /* 0x38 */
    uint32_t pcmbuf;       /* 0x3c the output ring: guest address */
    int32_t pcmbsize;      /* 0x40 samples */
    int32_t pcmbdist;      /* 0x44 samples between the channels' rings */
    struct {               /* 0x48 the request of the next ADXPD run */
        uint32_t ibuf;     /* 0x48 */
        int32_t niblk;     /* 0x4c frames of input (all channels) */
        int32_t nch;       /* 0x50 */
        int32_t blksize;   /* 0x54 */
        int32_t blknsmpl;  /* 0x58 */
        uint32_t pcmbuf;   /* 0x5c */
        int32_t pcmbsize;  /* 0x60 */
        int32_t pcmbdist;  /* 0x64 */
        int32_t wpos;      /* 0x68 where the owner lets it write */
        int32_t nroom;     /* 0x6c how many samples */
        int32_t lp_nsmpl;  /* 0x70 samples until the trap */
    } dp;
    int32_t ndecsmpl;      /* 0x74 */
    uint32_t getwrfunc;    /* 0x78 guest code address: where to write */
    uint32_t getwrobj;     /* 0x7c */
    uint32_t addwrfunc;    /* 0x80 guest code address: what was written */
    uint32_t addwrobj;     /* 0x84 */
    int32_t total_ndecsmpl; /* 0x88 */
    int32_t curwpos;       /* 0x8c */
    int32_t total_decsmpl; /* 0x90 samples of the last pass */
    int32_t total_decdtlen; /* 0x94 input bytes of the last pass */
    int16_t fmttype;       /* 0x98 */
    int16_t rsv9a;         /* 0x9a */
    int16_t cdctype;       /* 0x9c */
    int16_t rsv9e;         /* 0x9e */
    int16_t key[3];        /* 0xa0 the decoder's own scale key (k0, km, ka) */
    int16_t snap_key[3];   /* 0xa6 the key saved by ADXB_TakeSnapshot */
    int16_t snap_dly[2][2]; /* 0xac the histories saved by it */
    uint32_t ahx;          /* 0xb4 the AHX decoder attached to this object, guest address */
    int32_t nsmpl, nsmpl96; /* 0xb8 0xbc */
    uint8_t padc0[0xcc - 0xc0];
    int32_t ainf_len;      /* 0xcc */
    uint8_t ainf[16];      /* 0xd0 */
    int16_t def_outvol;    /* 0xe0 */
    int16_t def_pan[2];    /* 0xe2 */
    uint8_t pade6[2];
    uint32_t xdc;          /* 0xe8 Pro Logic II expansion attached */
    uint8_t padec[0xf4 - 0xec];
    int32_t cb_nbyte;      /* 0xf4 decoded bytes at the last report */
    int32_t xec;           /* 0xf8 */
    uint32_t cb_func;      /* 0xfc guest code address: the decode report */
    uint32_t cb_obj;       /* 0x100 */
} NadxB;

_Static_assert(sizeof(NadxB) == 0x104, "ADXB layout");

/* ADXSJD: the stream-joint decoder. stat: 0 idle, 1 header, 2 decoding, 3 ended, 4 error. */
typedef struct {
    int8_t used;        /* 0x00 */
    int8_t stat;        /* 0x01 */
    int8_t maxnch;      /* 0x02 */
    int8_t empty_end;   /* 0x03 SPSD/AU input: the stream ends when its joint is empty */
    uint32_t adxb;      /* 0x04 */
    uint32_t sji;       /* 0x08 input joint */
    uint32_t sjo[2];    /* 0x0c output joints, one per channel */
    Ck cki;             /* 0x14 the input chunk the decoder holds */
    Ck cko[2];          /* 0x1c the output chunks, one per channel */
    int32_t total_decsmpl; /* 0x2c */
    int32_t total_decdtlen; /* 0x30 */
    int32_t decpos;     /* 0x34 */
    int32_t maxdecsmpl; /* 0x38 */
    int32_t dtrpsmpl;   /* 0x3c trap sample count, -1 when none */
    int32_t dtrpcnt;    /* 0x40 */
    int32_t dtrpdtlen;  /* 0x44 */
    uint32_t dtrpfunc;  /* 0x48 guest code address */
    uint32_t dtrpobj;   /* 0x4c */
    uint32_t dfltfunc;  /* 0x50 guest code address */
    uint32_t dfltobj;   /* 0x54 */
    uint8_t spsdinfo[64]; /* 0x58 */
    int32_t hdrlen;     /* 0x98 */
    int32_t lnksw;      /* 0x9c */
    int32_t pad_nsmpl;  /* 0xa0 */
    int32_t skip_nsmpl; /* 0xa4 */
} NadxSjd;

_Static_assert(sizeof(NadxSjd) == 0xa8, "ADXSJD layout");

#endif
