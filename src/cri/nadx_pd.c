/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADXPD, CRI's ADX decoder object (subsystem "dec", nadx.h): the pool of sixteen decoders, the request/start/run protocol the block
 * decoder (ADXB) drives, and the run itself, which hands the pending frames to the ADX frame decoders (nadx_decode.c).
 *
 * A decoder is idle (stat 0) until a request names the input frames and the output buffers (EntryMono / EntrySte), then Start moves it to 1;
 * the next ExecHndl runs the whole request (stat 2) and leaves the number of frames done in ndecblk and stat 3; the owner Resets it to 0.
 * Retail replaces the Persona 4 float decoders with the integer ones here: the coefficients, history and scale key are in the object.
 * A stereo run that decodes an odd number of frames sets adxpd_internal_error (the left and right frames come in pairs). */
#include <stdint.h>
#include <string.h>

#include "nadx.h"
#include "nadx_obj.h"

extern float func_00539858(int32_t cutoff, int32_t sfreq, void *c1, void *c2);                                            /* ADX_GetCoefficient */
extern int32_t func_0053a410(void *, int32_t, void *, void *, int32_t, int32_t, void *, int32_t, int32_t);                /* mono decode */
extern int32_t func_0053ad00(void *, int32_t, void *, void *, void *, void *, int32_t, int32_t, void *, int32_t, int32_t); /* stereo decode */

static NadxPd *pd_pool(void)
{
    return P4_GPTR(NadxPd, NADX_ADXPD_POOL);
}

/* ADXPD_Init: forget every decoder. */
void func_0054cb78(void)
{
    memset(pd_pool(), 0, NADX_POOL * sizeof(NadxPd));
}

/* ADXPD_Create: the first free decoder, with the default coefficients of a 500 Hz cutoff at 44.1 kHz (ADXPD_SetCoef replaces them when a
 * header is read); 0 when all sixteen are taken. */
int32_t func_0054cbc8(void)
{
    NadxPd *pool = pd_pool(), *pd;
    int i;

    for (i = 0; i < NADX_POOL && pool[i].used != 0; i++)
        ;
    if (i == NADX_POOL)
        return 0;
    pd = &pool[i];
    memset(pd, 0, sizeof *pd);
    pd->used = 1;
    pd->xno = (uint32_t)i;
    func_00539858(500, 44100, &pd->k[0], &pd->k[1]);
    memset(pd->dly, 0, sizeof pd->dly);
    return (int32_t)P4_H2G(pd);
}

/* ADXPD_EntryMono / EntrySte: take a request while idle (the retail mono entry also stores its fifth argument as the right output). */
static int32_t entry(NadxPd *pd, void *ibuf, int32_t nblk, void *obuf_l, void *obuf_r, uint32_t nch)
{
    if (pd->stat != 0)
        return 0;
    pd->obuf_r = P4_H2G(obuf_r);
    pd->ibuf = P4_H2G(ibuf);
    pd->nblk = nblk;
    pd->obuf_l = P4_H2G(obuf_l);
    pd->nch = nch;
    return 1;
}

int32_t func_0054cd88(void *xpd, void *ibuf, int32_t nblk, void *obuf_l, void *obuf_r)
{
    return entry(xpd, ibuf, nblk, obuf_l, obuf_r, 1);
}

int32_t func_0054cde8(void *xpd, void *ibuf, int32_t nblk, void *obuf_l, void *obuf_r)
{
    return entry(xpd, ibuf, nblk, obuf_l, obuf_r, 1);
}

int32_t func_0054cdb8(void *xpd, void *ibuf, int32_t nblk, void *obuf_l, void *obuf_r)
{
    return entry(xpd, ibuf, nblk, obuf_l, obuf_r, 2);
}

/* ADXPD_Start: an idle decoder with a request is armed. Returns 1. */
int32_t func_0054ce18(void *xpd)
{
    NadxPd *pd = xpd;

    if (pd->stat == 0) {
        pd->ndecblk = 0;
        pd->stat = 1;
    }
    return 1;
}

/* ADXPD_Reset: a finished decoder goes back to idle. Returns the state it was in. */
int32_t func_0054ce60(void *xpd)
{
    NadxPd *pd = xpd;
    int32_t was = (int32_t)pd->stat;

    if (was == 3)
        pd->stat = 0;
    return was;
}

/* adxpd_error: note an internal inconsistency. */
int32_t func_0054ce80(void)
{
    P4_G32(NADX_ADXPD_ERROR) = 1;
    return 1;
}

/* ADXPD_ExecHndl: run an armed request to completion. The argument is the decoder's guest address, as in every call through the retail
 * object pointers. */
int32_t func_0054ce90(int32_t xpd)
{
    NadxPd *pd = P4_G2H((uint32_t)xpd);

    if (pd->stat == 1)
        pd->stat = 2;
    if (pd->stat != 2)
        return (int32_t)pd->stat;
    if (pd->nch == 1) {
        pd->ndecblk = func_0053a410(P4_G2H(pd->ibuf), pd->nblk, P4_G2H(pd->obuf_l), &pd->dly[0][0], pd->k[0], pd->k[1], &pd->key, pd->smul,
                                    pd->sadd);
    } else {
        pd->ndecblk = func_0053ad00(P4_G2H(pd->ibuf), pd->nblk, P4_G2H(pd->obuf_l), &pd->dly[0][0], P4_G2H(pd->obuf_r), &pd->dly[1][0],
                                    pd->k[0], pd->k[1], &pd->key, pd->smul, pd->sadd);
        if (pd->ndecblk % 2 == 1)
            P4_G32(NADX_ADXPD_ERROR) = 1;
    }
    pd->stat = 3;
    return 3;
}
