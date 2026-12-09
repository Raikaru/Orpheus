/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native SJMEM, CRI's memory stream joint (subsystem "sj", nadx.h): a joint over a block of memory that is read once from its start, how an
 * ADXT handle plays an ADX file that is already in memory (ADXT_StartMem). It has a data line only: line 1 holds what has not been read yet,
 * line 0 never holds anything. See nadx_sjrbf.c for the chunk protocol.
 *
 * Object (0x24 bytes, 32 in a pool), guest memory with a vtable the callers reach every operation through: +0 vtbl, +4 used, +8 uuid,
 * +12 bytes left, +16 read position, +20 the memory, +24 its size, +28 error function and +32 its object. Taking a chunk reads forward;
 * handing one back moves the read position back (the chunk must end where the position was, or it is an error); putting one anywhere is an
 * error unless it is empty. Every operation reports a NULL handle or an unused object through the SJ error report first. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_SJMEM_POOL 0x007AC7B8u   /* sjmem_obj[32] */
#define NADX_SJMEM_VTBL 0x007AC780u   /* sjmem_vtbl */
#define NADX_SJMEM_UUID 0x007C67F0u   /* sjmem_uuid */
#define NADX_SJMEM_ERR 0x00561808u    /* the default error function */
#define SJMEM_COUNT 32
#define SJ_ERR_ARG (-3)

typedef struct {
    uint32_t vtbl;   /* 0x00 */
    int32_t used;    /* 0x04 */
    uint32_t uuid;   /* 0x08 */
    int32_t ndata;   /* 0x0c bytes not read yet */
    int32_t rpos;    /* 0x10 */
    uint32_t buf;    /* 0x14 the memory, guest address */
    int32_t bsize;   /* 0x18 */
    uint32_t errfunc; /* 0x1c guest code address: (object, code, ...) */
    uint32_t errobj; /* 0x20 */
} NadxSjmem;

_Static_assert(sizeof(NadxSjmem) == 0x24, "SJMEM layout");

extern int32_t func_00561828(const char *what, const char *why);   /* the SJ error report */
extern void func_005617c0(void);   /* SJCRS_Lock */
extern void func_005617d8(void);   /* SJCRS_Unlock */

static const char *msg(uint32_t addr)
{
    return (const char *)P4_G2H(addr);
}

static void bad_arg(NadxSjmem *m)
{
    if (m->errfunc != 0) {
        void (*err)(void *, int32_t) = p4_fn_g2h_sig(m->errfunc, P4_SIG(2, 0, 1, 0, 0, 0, 0, 0));

        err(P4_G2H(m->errobj), SJ_ERR_ARG);
    }
}

/* A handle that is not NULL and is in use; the two messages of a failure are the operation's own. */
static int usable(NadxSjmem *m, uint32_t null_msg, uint32_t unused_msg)
{
    if (m == NULL) {
        func_00561828(msg(null_msg), msg(0x007C6820u));
        return 0;
    }
    if (m->used == 0) {
        func_00561828(msg(unused_msg), msg(0x007C6850u));
        return 0;
    }
    return 1;
}

/* SJMEM_Reset: everything is unread. */
int32_t func_00561ca8(void *sj)
{
    NadxSjmem *m = sj;

    if (!usable(m, 0x007C68B0u, 0x007C68C0u))
        return 0;
    m->rpos = 0;
    m->ndata = m->bsize;
    return m->bsize;
}

/* SJMEM_Create(buf, bsize): the first free joint of the pool over the memory; NULL when all 32 are used. */
int32_t func_005619b8(void *buf, int32_t bsize)
{
    NadxSjmem *pool = P4_GPTR(NadxSjmem, NADX_SJMEM_POOL), *m;
    int i;

    for (i = 0; i < SJMEM_COUNT && pool[i].used != 0; i++)
        ;
    if (i == SJMEM_COUNT)
        return 0;
    m = &pool[i];
    m->used = 1;
    m->vtbl = NADX_SJMEM_VTBL;
    m->buf = P4_H2G(buf);
    m->bsize = bsize;
    m->uuid = NADX_SJMEM_UUID;
    m->errfunc = NADX_SJMEM_ERR;
    m->errobj = P4_H2G(m);
    func_00561ca8(m);
    return (int32_t)P4_H2G(m);
}

/* SJMEM_Destroy */
int32_t func_00561ab0(void *sj)
{
    NadxSjmem *m = sj;

    if (!usable(m, 0x007C6810u, 0x007C6840u))
        return 0;
    memset(m, 0, sizeof *m);
    return 0;
}

/* SJMEM_GetUuid */
int32_t func_00561b70(void *sj)
{
    NadxSjmem *m = sj;

    if (!usable(m, 0x007C6870u, 0x007C6880u))
        return 0;
    return (int32_t)m->uuid;
}

/* SJMEM_EntryErrFunc(sj, func, obj) */
int32_t func_00561c18(void *sj, int32_t func, int32_t obj)
{
    NadxSjmem *m = sj;

    if (!usable(m, 0x007C6890u, 0x007C68A0u))
        return 0;
    m->errobj = (uint32_t)obj;
    m->errfunc = (uint32_t)func;
    return 1;
}

/* SJMEM_GetChunk(sj, line, nbyte, ck): line 1 gives up to nbyte unread bytes, line 0 nothing. */
int32_t func_00561db8(void *sj, int32_t line, int32_t nbyte, void *ck_)
{
    NadxSjmem *m = sj;
    Ck *ck = ck_;

    if (!usable(m, 0x007C68D0u, 0x007C68E0u))
        return 0;
    if (line == 0) {
        ck->data = 0;
        ck->len = 0;
    } else if (line == 1) {
        int32_t n = m->ndata < nbyte ? m->ndata : nbyte;

        ck->len = n;
        ck->data = m->buf + (uint32_t)m->rpos;
        m->rpos += n;
        ck->len = n;
        m->ndata -= n;
    } else {
        ck->data = 0;
        ck->len = 0;
        bad_arg(m);
    }
    return 0;
}

/* SJMEM_PutChunk(sj, line, ck): nothing can be put on a memory joint. */
int32_t func_00561ee8(void *sj, int32_t line, void *ck_)
{
    NadxSjmem *m = sj;
    Ck *ck = ck_;

    if (!usable(m, 0x007C68F0u, 0x007C6900u))
        return 0;
    if (ck->len > 0 && ck->data != 0 && line != 0 && line != 1) {
        ck->data = 0;
        ck->len = 0;
        bad_arg(m);
    }
    return 0;
}

/* SJMEM_UngetChunk(sj, line, ck): the chunk goes back in front of the read position, which must be where it ended. */
int32_t func_00561fd8(void *sj, int32_t line, void *ck_)
{
    NadxSjmem *m = sj;
    Ck *ck = ck_;

    if (!usable(m, 0x007C6910u, 0x007C6920u))
        return 0;
    if (ck->len <= 0 || ck->data == 0)
        return 0;
    if (line == 1) {
        int32_t rpos = m->rpos - ck->len;
        int32_t ndata = m->ndata + ck->len;

        if (rpos < 0)
            rpos = 0;
        m->rpos = rpos;
        if (ndata > m->bsize)
            ndata = m->bsize;
        m->ndata = ndata;
        if (rpos != (int32_t)(ck->data - m->buf))
            bad_arg(m);
    } else if (line == 0) {
        bad_arg(m);
    } else {
        ck->data = 0;
        ck->len = 0;
        bad_arg(m);
    }
    return 0;
}

/* SJMEM_IsGetChunk(sj, line, nbyte, &got): whether a GetChunk of nbyte would be filled; got is what it would give. */
int32_t func_00562140(void *sj, int32_t line, int32_t nbyte, void *got)
{
    NadxSjmem *m = sj;
    int32_t n = 0;

    if (!usable(m, 0x007C6930u, 0x007C6940u))
        return 0;
    if (line == 1)
        n = m->ndata < nbyte ? m->ndata : nbyte;
    else if (line != 0)
        bad_arg(m);
    *(int32_t *)got = n;
    return n == nbyte;
}

/* The same, under the joint lock the vtable entry takes. */
int32_t func_005620d8(void *sj, int32_t line, int32_t nbyte, void *got)
{
    int32_t r;

    func_005617c0();
    r = func_00562140(sj, line, nbyte, got);
    func_005617d8();
    return r;
}
