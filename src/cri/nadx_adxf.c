/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXF, CRI's file layer above the stream controller (subsystem "stm", nadx.h): a file opened by name (ADXF_Open), read in whole sectors
 * into a buffer the caller owns (ADXF_ReadNw: a ring joint is made over the buffer and handed to the stream), stopped, and polled by the file
 * server. The sixteen 0x44-byte handles are in the retail image; each owns a stream (ADXSTM, nadx_stm.c) created when the handle is.
 *
 * Handle states (stat): 1 idle, 2 reading, 3 the read has ended, 4 error. The server (ExecServer, one pass of ExecFsSvr) copies the stream's
 * state and its position into the handle; when a read has ended or failed the position moves on by the sectors the stream brought and the
 * read's joint is released. A stop request left by the caller (stopflg) is carried out once the stream is idle again. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_ADXF_POOL 0x00784A60u     /* adxf_obj[16] */
#define NADX_ADXF_FSGUARD 0x00787538u  /* ADXT_ExecFsSvr's step word: non-zero while a pass runs */
#define NADX_ADXF_DEBUG 0x007852A0u    /* a debug switch word (1: cache maintenance on the read buffer) */
#define NADX_MSG 0x007C0000u
#define NADX_ADXF_INITCNT 0x00784A58u  /* ADXF_Init nesting count */
#define NADX_ADXF_VERSION 0x00997028u  /* a word that holds the address of the library's version string */
#define NADX_ADXF_VERSTR 0x007C1A88u
#define ADXF_COUNT 16

enum { F_IDLE = 1, F_READ = 2, F_END = 3, F_ERROR = 4 };

typedef struct {
    int8_t used;     /* 0x00 */
    int8_t stat;     /* 0x01 */
    int8_t rdflg;    /* 0x02 a ReadNw call is setting up */
    int8_t stopflg;  /* 0x03 a stop was requested while reading */
    uint32_t stm;    /* 0x04 the stream, guest address */
    uint32_t sj;     /* 0x08 the ring joint over the read buffer (0: none) */
    int32_t fsct;    /* 0x0c sectors in the file */
    int32_t fsize;   /* 0x10 bytes */
    int32_t pos;     /* 0x14 the next sector to read */
    int32_t rdstart; /* 0x18 first sector of the read in progress */
    int32_t rdcount; /* 0x1c its sectors */
    int32_t rddone;  /* 0x20 sectors the stream has brought */
    uint32_t buf;    /* 0x24 the read buffer, guest address */
    int32_t buflen;  /* 0x28 */
    int32_t reqsct;  /* 0x2c the most sectors per stream request */
    int32_t base;    /* 0x30 first sector of the file's range */
    uint32_t dir;    /* 0x34 directory list the name is relative to */
    uint32_t fname;  /* 0x38 */
    int32_t pad3c;   /* 0x3c */
    int32_t sct64;   /* 0x40 */
} NadxAdxf;

_Static_assert(sizeof(NadxAdxf) == 0x44, "ADXF layout");

extern void func_0053e088(void);                                                    /* the file-server lock */
extern void func_0053e0a0(void);                                                    /* and its unlock */
extern void func_0053ae08(const char *msg);                                         /* ADXERR_CallErrFunc1 */
extern void func_00539818(void);                                                    /* ADXCRS_Lock */
extern void func_00539830(void);                                                    /* ADXCRS_Unlock */
extern void func_0053b5d0(int32_t cmd, int32_t sub, uint32_t adxf, int32_t prm1, int32_t prm2);   /* adxf_SetCmdHstry */
extern void func_00503b98(uint32_t start, uint32_t end);                           /* writes back and invalidates the cache lines of a range */
extern void func_0053cd60(void *h);                                                 /* releases the read's joint after a stop or an end */
extern void func_0053ce00(void *h);                                                 /* ADXF_Close */

extern int32_t func_00545fc8(void *sj, int32_t mode);                               /* ADXSTM_Create */
extern void func_005461c8(void *stm, const char *name, void *dir, int32_t start, int32_t length);   /* bind and wait */
extern void *func_00546368(void *stm);                                            /* ADXSTM_GetStat */
extern void func_005462e0(void *stm);                                               /* ADXSTM_ReleaseFile */
extern void func_00546638(void *stm);                                               /* ADXSTM_Stop */
extern void func_00546718(void *stm, int32_t nsct);                                 /* ADXSTM_SetEos */
extern int32_t func_00547318(void *stm, int32_t sj);                                  /* ADXSTM_SetSj */
extern int32_t func_00547008(void *stm, int32_t nsct);                              /* ADXSTM_SetReqRdSct */
extern int32_t func_00547138(void *stm, int32_t sw);                                /* ADXSTM_SetFlag */
extern void func_005463a8(void *stm, int32_t pos);                                  /* the locked position setter */
extern void func_00546510(void *stm, int32_t nsct);                                 /* ADXSTM_Start */
extern void *func_00546410(void *stm);                                            /* ADXSTM_Tell */
extern int32_t func_00547598(void *stm);                                            /* waits for the file size */
extern void *func_00547068(void *stm);                                            /* the file's size in bytes */
extern void *func_005470a8(void *stm);                                            /* the file's size in sectors */
extern int32_t func_00562388(void *buf, int32_t bsize, int32_t xsize);                /* SJRBF_Create under the joint lock */
extern void func_00546d90(void);                                                    /* ADXSTM_ExecServer under its lock */
extern void func_00546e38(void);                                                    /* cvFsExecServer under its lock */
extern void func_0053d708(void);                                                    /* ADXF_ExecServer under its lock */
extern int32_t func_00558500(void);                                                 /* the device servers' pass */

static NadxAdxf *pool(void)
{
    return P4_GPTR(NadxAdxf, NADX_ADXF_POOL);
}

static void fail(uint32_t off)
{
    func_0053ae08((const char *)P4_G2H(NADX_MSG + off));
}

static int32_t g(const void *p)
{
    return (int32_t)P4_H2G(p);
}

/* The four ADXSTM accessors below are the decomp's lock wrappers, typed `void *` (a host pointer) by their definitions on x64; the value is the status, offset or size. */
#define STM_INT(call) ((int32_t)P4_H2G(call))

/* The cache lines of a buffer, written back and invalidated (a range: its first byte through its last). */
void func_0053b060(void *buf, int32_t n)
{
    uint32_t start = P4_H2G(buf);

    func_00503b98(start, start + (uint32_t)n - 1);
}

/* ADXF_Init's own part: the handle pool, the partition tables and their sector maps cleared, nesting counted. */
void func_0053b080(void)
{
    P4_G32(NADX_ADXF_VERSION) = NADX_ADXF_VERSTR;
    if (P4_G32(NADX_ADXF_INITCNT) == 0) {
        memset(P4_G2H(NADX_ADXF_POOL), 0, ADXF_COUNT * sizeof(NadxAdxf));
        memset(P4_G2H(0x00784EA0u), 0, 1024);
        memset(P4_G2H(0x007852A8u), 255, 256);
        memset(P4_G2H(0x007853A8u), 0, 32);
        P4_G32(0x007853D4u) = (uint32_t)-1;
        P4_G32(0x007853D8u) = 1;
        P4_G32(0x007853C8u) = 0;
        P4_G32(NADX_ADXF_DEBUG) = 0;
        P4_G32(0x007853CCu) = 0;
        P4_G32(0x007853D0u) = 0;
    }
    P4_G32(NADX_ADXF_INITCNT)++;
}

/* The first free handle, NULL when all sixteen are used. */
int32_t func_0053c770(void)
{
    NadxAdxf *p = pool();
    int i;

    for (i = 0; i < ADXF_COUNT; i++)
        if (p[i].used == 0)
            return (int32_t)P4_H2G(&p[i]);
    return 0;
}

/* adxf_CreateAdxFs: a handle with a stream of its own (a normal one: mode 256) and no file yet. */
int32_t func_0053c7c8(void)
{
    NadxAdxf *h = P4_G2H((uint32_t)func_0053c770());
    int32_t stm;

    if (h == NULL) {
        fail(0x1d38);
        return 0;
    }
    stm = func_00545fc8(NULL, 256);
    h->stm = (uint32_t)stm;
    if (stm == 0) {
        fail(0x1d70);
        return 0;
    }
    h->used = 1;
    h->stat = F_IDLE;
    h->rdstart = 0;
    h->rdcount = 0;
    h->rddone = 0;
    h->rdflg = 0;
    h->sj = 0;
    h->stopflg = 0;
    h->reqsct = 512;
    return (int32_t)P4_H2G(h);
}

/* adxf_SetFileInfoEx(h, name, dir): bind the stream to the file and take its size. -1 when the stream could not open it. */
int32_t func_0053c860(void *hn, const char *name, void *dir)
{
    NadxAdxf *h = hn;
    void *stm = P4_G2H(h->stm);

    if (name == NULL) {
        fail(0x1da8);
        return -1;
    }
    h->fname = P4_H2G(name);
    h->dir = P4_H2G(dir);
    h->pos = 0;
    func_005461c8(stm, name, dir, 0, 0xfffff);
    if (STM_INT(func_00546368(stm)) == F_ERROR) {
        p3nat_cover("ADXF: the stream could not open the file");
        func_005462e0(stm);
        return -1;
    }
    h->fsize = STM_INT(func_00547068(stm));
    h->pad3c = 0;
    h->sct64 = h->fsct = STM_INT(func_005470a8(stm));
    return 0;
}

/* ADXF_Open(name, dir): a handle on the file, NULL if there is none free or the file cannot be opened. */
int32_t func_0053c958(const char *name, void *dir)
{
    int32_t hn;

    func_0053b5d0(1, 0, g(name), g(dir), -1);
    hn = func_0053c7c8();
    if (hn != 0 && func_0053c860(P4_G2H((uint32_t)hn), name, dir) < 0) {
        func_0053ce00(P4_G2H((uint32_t)hn));
        hn = 0;
    }
    func_0053b5d0(1, 1, g(name), g(dir), -1);
    return hn;
}

/* Start a read of up to nsct sectors from the handle's position into the joint. Returns the sectors the read covers (0 at the end of the
 * file, which ends the handle's state at once). */
int32_t func_0053cf40(void *hn, int32_t nsct, void *sj)
{
    NadxAdxf *h = hn;
    void *stm = P4_G2H(h->stm);
    int32_t n, ret;

    if (STM_INT(func_00546368(stm)) != F_IDLE)
        func_00546638(stm);
    func_00539818();
    n = h->fsct - h->pos;
    h->rddone = 0;
    if (nsct < n)
        n = nsct;
    h->rdstart = h->base + h->pos;
    h->rdcount = n;
    if (n == 0) {
        p3nat_cover("ADXF: read at the end of the file");
        h->stat = F_END;
        ret = 0;
    } else {
        func_00546718(stm, -1);
        func_00547318(stm, g(sj));
        func_00547008(stm, h->reqsct);
        h->stat = F_READ;
        h->stopflg = 0;
        func_00547138(stm, 0);
        func_005463a8(stm, h->pos);
        func_00546510(stm, h->rdcount);
        ret = h->rdcount;
    }
    func_00539830();
    return ret;
}

/* adxf_ReadNw32(h, nsct, buf): read nsct sectors from the current position into buf (a ring joint is made over it). -3 for a bad argument, -1
 * if a read is already set up, -2 when no joint can be made; otherwise the sectors the read covers. */
int32_t func_0053d1f0(void *hn, int32_t nsct, void *buf)
{
    NadxAdxf *h = hn;
    void *sj;
    int32_t bytes, r;

    func_0053b5d0(4, 0, g(h), nsct, g(buf));
    if (h == NULL) {
        fail(0x1e68);
        return -3;
    }
    if (nsct < 0) {
        fail(0x1e90);
        return -3;
    }
    if (buf == NULL) {
        fail(0x1ec0);
        return -3;
    }
    if (h->stat == F_READ) {
        p3nat_cover("ADXF: ReadNw while a read is running");
        return 0;
    }
    if (h->sj != 0) {
        fail(0x1ee8);
        return -1;
    }
    bytes = nsct << 11;
    sj = P4_G2H(func_00562388(buf, bytes, 0));
    if (sj == NULL)
        return -2;
    func_00539818();
    h->buf = P4_H2G(buf);
    h->sj = P4_H2G(sj);
    h->buflen = bytes;
    if (P4_G32(NADX_ADXF_DEBUG) == 1)
        func_0053b060(buf, bytes);
    func_00539830();
    r = func_0053cf40(h, nsct, P4_G2H(h->sj));
    if (r > 0) {
        h->rdflg = 0;
    } else {
        func_00539818();
        if (h->sj != 0) {
            void *joint = P4_G2H(h->sj);
            void (*destroy)(void *) = p4_fn_g2h_sig(sj_vt(joint)[3], P4_SIG(1, 0, 1, 0, 0, 0, 0, 0));

            destroy(joint);
            h->sj = 0;
        }
        func_00539830();
        h->rdflg = 0;
    }
    func_0053b5d0(4, 1, g(h), nsct, g(buf));
    return r;
}

/* ADXF_ReadNw: the buffer must be 64-byte aligned. */
int32_t func_0053d3d8(void *hn, int32_t nsct, void *buf)
{
    if (((uintptr_t)P4_H2G(buf) & 0x3f) != 0) {
        fail(0x1f18);
        return -3;
    }
    return func_0053d1f0(hn, nsct, buf);
}

/* adxf_Stop: stop a read in progress; the position advances by what arrived. Returns the position. */
int32_t func_0053d450(void *hn)
{
    NadxAdxf *h = hn;
    void *stm;

    func_0053b5d0(5, 0, g(h), -1, -1);
    if (h == NULL) {
        fail(0x1f50);
        return -3;
    }
    if (h->stat == F_IDLE)
        return h->pos;
    if (h->stat == F_END) {
        p3nat_cover("ADXF: Stop after the read ended");
        h->stat = F_IDLE;
        return h->pos;
    }
    if (h->stm == 0) {
        fail(0x1f78);
        return -1;
    }
    p3nat_cover("ADXF: Stop of a read in progress");
    stm = P4_G2H(h->stm);
    func_00546638(stm);
    func_00539818();
    h->rddone = STM_INT(func_00546410(stm)) - h->pos;
    func_0053cd60(h);
    h->stat = F_IDLE;
    func_00539830();
    func_0053b5d0(5, 1, g(h), -1, -1);
    return h->pos;
}

/* ADXF_Stop with the file-server lock around it. */
int32_t func_0053d418(void *hn)
{
    int32_t r;

    func_0053e088();
    r = func_0053d450(hn);
    func_0053e0a0();
    return r;
}

/* The server's step of one handle. */
int32_t func_0053d640(void *hn)
{
    NadxAdxf *h = hn;
    void *stm = P4_G2H(h->stm);
    int8_t stopflg;

    if (h->stat == F_READ) {
        int32_t done;

        h->stat = (int8_t)STM_INT(func_00546368(stm));
        done = STM_INT(func_00546410(stm)) - h->pos;
        h->rddone = done;
        if ((uint8_t)(h->stat - 3) < 2) {
            p3nat_cover("ADXF: the server saw a read end");
            h->pos += done;
            func_0053cd60(h);
        }
    }
    stopflg = h->stopflg;
    if (stopflg == 1) {
        int32_t st = STM_INT(func_00546368(stm));

        if (st == stopflg) {
            p3nat_cover("ADXF: the server carried out a stop request");
            h->rddone = STM_INT(func_00546410(stm)) - h->pos;
            func_0053cd60(h);
            h->stat = (int8_t)st;
            h->stopflg = 0;
        }
    }
    return 0;
}

/* ADXF_ExecServer (retail 0x0053d730, defined by overrides/0053d730.c: the decomp attributes the address to a twin of P4's DTX_ExecServer):
 * one step of every used handle. */
void nadx_adxf_exec_server(void)
{
    NadxAdxf *p = pool();
    int i;

    func_00539818();
    for (i = 0; i < ADXF_COUNT; i++)
        if (p[i].used == 1)
            func_0053d640(&p[i]);
    func_00539830();
    return;
}

/* The size in bytes of the file the handle's stream has bound (waiting for the stream to know it); -3 for no handle, -5 if the stream failed. */
int32_t func_0053da18(void *hn)
{
    NadxAdxf *h = hn;
    void *stm;

    if (h == NULL) {
        fail(0x2078);
        return -3;
    }
    stm = P4_G2H(h->stm);
    if (h->fsize > 0x7ffff7ff) {
        p3nat_cover("ADXF: waited for the file size");
        func_00547598(stm);
        if (STM_INT(func_00546368(stm)) == F_ERROR)
            return -5;
    }
    h->fsize = STM_INT(func_00547068(stm));
    return h->fsize;
}

/* The handle's sector count from its size, rounded up. */
int32_t func_0053d9a0(void *hn)
{
    NadxAdxf *h = hn;
    int32_t size = func_0053da18(h);

    {
        int32_t x = (int32_t)((uint32_t)size + 2047u); /* round up, then divide: the compiler's signed division by 2048 */

        h->fsct = (x + (x < 0 ? 2047 : 0)) >> 11;
    }
    return h->fsct;
}

/* One pass of the file servers: the device servers, CVFS and the stream controller around the ADXF handles, in a fixed order. The step word
 * shows where the pass is (2..8), 0 when none runs; a pass that finds one running leaves. */
int32_t func_0053e0e0(void)
{
    func_00539818();
    if (P4_G32(NADX_ADXF_FSGUARD) != 0) {
        func_00539830();
        return 0;
    }
    P4_G32(NADX_ADXF_FSGUARD) = 1;
    func_00539830();
    P4_G32(NADX_ADXF_FSGUARD) = 2;
    func_00558500();
    P4_G32(NADX_ADXF_FSGUARD) = 3;
    func_00546e38();
    P4_G32(NADX_ADXF_FSGUARD) = 4;
    func_00546d90();
    P4_G32(NADX_ADXF_FSGUARD) = 5;
    func_0053d708();
    P4_G32(NADX_ADXF_FSGUARD) = 6;
    func_00546d90();
    P4_G32(NADX_ADXF_FSGUARD) = 7;
    func_00546e38();
    P4_G32(NADX_ADXF_FSGUARD) = 8;
    {
        int32_t r = func_00558500();

        P4_G32(NADX_ADXF_FSGUARD) = 0;
        return r;
    }
}
