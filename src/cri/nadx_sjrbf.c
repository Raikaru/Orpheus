/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native SJRBF, CRI's ring-buffer stream joint (subsystem "sj", nadx.h): the joint that carries the decoder's input (a file stream's ring) and
 * its output (one ring per channel) between the stages of an ADXT handle.
 *
 * A joint is a ring of `bsize` bytes with an `xsize`-byte extra area behind its end, split in two lines: line 0 holds the room that may be
 * written, line 1 the data that may be read (SJ_LINE_FREE, SJ_LINE_DATA in nadx_sjd.c). A reader or writer takes a chunk from a line
 * (GetChunk: at most the bytes that are contiguous in the ring plus the extra area, so a block never has to wrap), works on it, and either
 * puts it on the other line (PutChunk: room becomes data, data becomes room) or hands it back (UngetChunk: only the last chunk taken from the
 * line can be handed back). A data chunk that touches the extra area is mirrored: what lies in the extra area is copied to the start of the
 * ring, and what lies at the start to the extra area, so both views of a block that crosses the end hold the same bytes.
 *
 * The object (0x40 bytes, 256 in a pool) is guest memory: its vtable is shared with the callers, which reach every operation through it
 * (the lock wrappers around these bodies are the vtable's entries). The flow counters count the bytes taken from and put on each line. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_SJRBF_POOL 0x007ACCA0u   /* sjrbf_obj[256] */
#define NADX_SJRBF_VTBL 0x007ACC68u   /* sjrbf_vtbl */
#define NADX_SJRBF_UUID 0x007C6950u   /* sjrbf_uuid */
#define SJRBF_COUNT 256
#define SJ_ERR_ARG (-3)               /* the error code of a bad line id or a chunk that does not belong */

typedef struct {
    uint32_t vtbl;    /* 0x00 */
    int32_t used;     /* 0x04 */
    uint32_t uuid;    /* 0x08 */
    int32_t ndata;    /* 0x0c bytes on line 1 */
    int32_t nroom;    /* 0x10 bytes on line 0 */
    int32_t wpos;     /* 0x14 where line 0's next chunk starts */
    int32_t rpos;     /* 0x18 where line 1's next chunk starts */
    uint32_t buf;     /* 0x1c the ring, guest address */
    int32_t bsize;    /* 0x20 */
    int32_t xsize;    /* 0x24 the extra area behind the end */
    int32_t flow[2][2]; /* 0x28 per line: bytes taken, bytes put */
    uint32_t errfunc; /* 0x38 guest code address: (object, code, ...) */
    uint32_t errobj;  /* 0x3c */
} NadxSjrbf;

_Static_assert(sizeof(NadxSjrbf) == 0x40, "SJRBF layout");

extern int32_t func_00562240(const char *what, const char *why);   /* the SJ error report */
extern void p3n_sjrbf_error(void) __asm__("func_00562220");       /* the default error function */

static const char *msg(uint32_t addr)
{
    return (const char *)P4_G2H(addr);
}

static int32_t min32(int32_t a, int32_t b)
{
    return a < b ? a : b;
}

/* Report a bad argument through the object's error function, when it has one. */
static void bad_arg(NadxSjrbf *rbf)
{
    if (rbf->errfunc != 0) {
        void (*err)(void *, int32_t) = p4_fn_g2h_sig(rbf->errfunc, P4_SIG(2, 0, 1, 0, 0, 0, 0, 0));

        err(P4_G2H(rbf->errobj), SJ_ERR_ARG);
    }
}

/* The checks every operation starts with: a handle, a used object, and (when `ring`) a ring size. Reports the first failure. */
static int usable(NadxSjrbf *rbf, uint32_t null_a, uint32_t null_b, uint32_t unused_a, uint32_t unused_b, int ring, uint32_t size_a, uint32_t size_b)
{
    if (rbf == NULL) {
        func_00562240(msg(null_a), msg(null_b));
        return 0;
    }
    if (rbf->used == 0) {
        func_00562240(msg(unused_a), msg(unused_b));
        return 0;
    }
    if (ring && rbf->bsize == 0) {
        func_00562240(msg(size_a), msg(size_b));
        return 0;
    }
    return 1;
}

/* SJRBF_Reset: everything is room, nothing is data. */
int32_t func_005625b0(void *sj)
{
    NadxSjrbf *rbf = sj;

    if (!usable(rbf, 0x007C69D0u, 0x007C6980u, 0x007C69E0u, 0x007C69B0u, 0, 0, 0))
        return 0;
    rbf->flow[1][1] = 0;
    rbf->nroom = rbf->bsize;
    rbf->ndata = 0;
    rbf->wpos = 0;
    rbf->rpos = 0;
    rbf->flow[0][0] = 0;
    rbf->flow[0][1] = 0;
    rbf->flow[1][0] = 0;
    return rbf->bsize;
}

/* SJRBF_Create(buf, bsize, xsize): the first free joint of the pool over a ring the caller owns; NULL when all 256 are used. */
int32_t func_005623e0(void *buf, int32_t bsize, int32_t xsize)
{
    NadxSjrbf *pool = P4_GPTR(NadxSjrbf, NADX_SJRBF_POOL), *rbf;
    int i;

    for (i = 0; i < SJRBF_COUNT && pool[i].used != 0; i++)
        ;
    if (i == SJRBF_COUNT)
        return 0;
    rbf = &pool[i];
    rbf->used = 1;
    rbf->vtbl = NADX_SJRBF_VTBL;
    rbf->buf = P4_H2G(buf);
    rbf->bsize = bsize;
    rbf->xsize = xsize;
    rbf->uuid = NADX_SJRBF_UUID;
    rbf->errfunc = P4_FN_H2G(p3n_sjrbf_error);
    rbf->errobj = P4_H2G(rbf);
    func_005625b0(rbf);
    return (int32_t)P4_H2G(rbf);
}

/* SJRBF_Destroy: clear the object, which frees its slot. */
int32_t func_005624e0(void *sj)
{
    NadxSjrbf *rbf = sj;

    if (!usable(rbf, 0x007C6970u, 0x007C6980u, 0x007C69A0u, 0x007C69B0u, 0, 0, 0))
        return 0;
    memset(rbf, 0, sizeof *rbf);
    return 0;
}

/* SJRBF_GetNumData(sj, line): the bytes waiting on a line. */
int32_t func_00562630(void *sj, int32_t line)
{
    NadxSjrbf *rbf = sj;

    if (line == 1)
        return rbf->ndata;
    if (line == 0)
        return rbf->nroom;
    bad_arg(rbf);
    return 0;
}

/* SJRBF_GetChunk(sj, line, nbyte, ck): take up to nbyte contiguous bytes from the line. */
int32_t func_005626e0(void *sj, int32_t line, int32_t nbyte, void *ck_)
{
    NadxSjrbf *rbf = sj;
    Ck *ck = ck_;
    int32_t n;

    if (!usable(rbf, 0x007C69F0u, 0x007C6980u, 0x007C6A00u, 0x007C69B0u, 1, 0x007C6A10u, 0x007C6A20u))
        return 0;
    if (line == 0) {
        n = min32(min32(rbf->nroom, rbf->bsize - rbf->wpos + rbf->xsize), nbyte);
        ck->len = n;
        ck->data = rbf->buf + (uint32_t)rbf->wpos;
        rbf->wpos = (rbf->wpos + n) % rbf->bsize;
        rbf->nroom -= n;
        rbf->flow[0][0] += n;
    } else if (line == 1) {
        n = min32(min32(rbf->ndata, rbf->bsize - rbf->rpos + rbf->xsize), nbyte);
        ck->len = n;
        ck->data = rbf->buf + (uint32_t)rbf->rpos;
        rbf->rpos = (rbf->rpos + n) % rbf->bsize;
        rbf->ndata -= n;
        rbf->flow[1][0] += n;
    } else {
        ck->data = 0;
        ck->len = 0;
        bad_arg(rbf);
    }
    return 0;
}

/* SJRBF_PutChunk(sj, line, ck): a chunk taken from the other line goes onto this one. Data that lies in the extra area, or at the start of
 * the ring, is mirrored so that both views of a block crossing the end agree. */
int32_t func_005628d0(void *sj, int32_t line, void *ck_)
{
    NadxSjrbf *rbf = sj;
    Ck *ck = ck_;

    if (!usable(rbf, 0x007C6A38u, 0x007C6980u, 0x007C6A48u, 0x007C69B0u, 0, 0, 0))
        return 0;
    if (ck->len <= 0 || ck->data == 0)
        return 0;
    if (line == 1) {
        uint8_t *buf = P4_G2H(rbf->buf);
        int32_t off = (int32_t)(ck->data - rbf->buf), end;

        rbf->ndata += ck->len;
        if (off < rbf->xsize)   /* inside the extra area's span at the ring start: copy to the extra area */
            memcpy(buf + rbf->bsize + off, P4_G2H(ck->data), (size_t)min32(ck->len, rbf->xsize - off));
        end = off + ck->len;
        if (end > rbf->bsize) { /* spills into the extra area: copy to the ring start */
            int32_t n = min32(ck->len, end - rbf->bsize);

            memcpy(buf, buf + (end - n), (size_t)n);
        }
        rbf->flow[1][1] += ck->len;
    } else if (line == 0) {
        rbf->nroom += ck->len;
        rbf->flow[0][1] += ck->len;
    } else {
        ck->data = 0;
        ck->len = 0;
        bad_arg(rbf);
    }
    return 0;
}

/* SJRBF_UngetChunk(sj, line, ck): hand the last chunk taken from the line back. It must end where the line's position is, or it is an
 * error; the flow counter still takes the bytes off. */
int32_t func_00562aa0(void *sj, int32_t line, void *ck_)
{
    NadxSjrbf *rbf = sj;
    Ck *ck = ck_;
    int32_t before, here;

    if (!usable(rbf, 0x007C6A58u, 0x007C6980u, 0x007C6A68u, 0x007C69B0u, 1, 0x007C6A78u, 0x007C6A20u))
        return 0;
    if (ck->len <= 0 || ck->data == 0)
        return 0;
    if (line == 0) {
        before = (rbf->wpos + rbf->bsize - ck->len) % rbf->bsize;
        here = (int32_t)(ck->data - rbf->buf) % rbf->bsize;
        if (before == here) {
            rbf->wpos = before;
            rbf->nroom += ck->len;
        } else {
            bad_arg(rbf);
        }
        rbf->flow[0][0] -= ck->len;
    } else if (line == 1) {
        before = (rbf->rpos + rbf->bsize - ck->len) % rbf->bsize;
        here = (int32_t)(ck->data - rbf->buf) % rbf->bsize;
        if (before == here) {
            rbf->rpos = before;
            rbf->ndata += ck->len;
        } else {
            bad_arg(rbf);
        }
        rbf->flow[1][0] -= ck->len;
    } else {
        ck->data = 0;
        ck->len = 0;
        bad_arg(rbf);
    }
    return 0;
}
