/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native LSC, CRI's load sequence controller (subsystem "stm", nadx.h): 32 objects of 0x238 bytes in the retail image, each a list of stream
 * entries (file ranges) that are read one after another through a stream (ADXSTM). The functions here are the pool, its init, and the server
 * pass; the per-entry state steps (waiting, reading, ended) are retail assembly with no translation (lsc_StatWait/Read/End at 0x0055ddc8,
 * 0x0055def0, 0x0055dfb8) and run only for an object that has entries, which nothing in the game's routes creates.
 *
 * Object fields used here (bytes): +0 used, +1 stat (2: executing), +4 pause, +32 rpos (the entry being served), +36 nstm (entries), and the
 * entries' state words from +80 in steps of 32 (0 wait, 1 read, 2 end). */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_LSC_POOL 0x007A32A0u    /* lsc_obj[32] */
#define NADX_LSC_INITCNT 0x007A3298u /* LSC_Init nesting count */
#define LSC_COUNT 32
#define LSC_SIZE 0x238

enum { LSC_STAT_EXEC = 2, STM_WAIT = 0, STM_READ = 1, STM_END = 2 };

extern void func_0055db88(void);                    /* LSC_LockCrs */
extern void func_0055dba8(void);                    /* LSC_UnlockCrs */
extern void func_0055dc78(void);                    /* a hook with an empty body */
extern void func_0055dbc0(void *errfn, void *obj);  /* LSC_EntryErrFunc */
extern void func_0055ddc8(void *lsc);               /* lsc_StatWait */
extern void func_0055def0(void *lsc);               /* lsc_StatRead */
extern void func_0055dfb8(void *lsc);               /* lsc_StatEnd */

static uint8_t *pool(void)
{
    return P4_GPTR(uint8_t, NADX_LSC_POOL);
}

/* lsc_SearchFreeObj: the first unused object, NULL when all 32 are used. */
int32_t func_0055d240(void)
{
    uint8_t *p = pool();
    int i;

    for (i = 0; i < LSC_COUNT; i++)
        if (p[i * LSC_SIZE] == 0)
            return (int32_t)P4_H2G(p + i * LSC_SIZE);
    return 0;
}

/* The state of the entry being served. */
static int32_t entry_stat(void *lsc)
{
    return S32(lsc, 80 + 32 * S32(lsc, 32));
}

/* lsc_ExecHndl: the step of one object: not while paused, not unless executing and holding entries; then the step that belongs to the state
 * of the entry being served (each step may move on to the next entry, so the state is read again after it). */
void func_0055e0c0(void *lsc)
{
    if (S8(lsc, 4) == 1 || S8(lsc, 1) != LSC_STAT_EXEC || S32(lsc, 36) <= 0)
        return;
    if (entry_stat(lsc) == STM_READ)
        func_0055def0(lsc);
    if (entry_stat(lsc) == STM_END)
        func_0055dfb8(lsc);
    if (entry_stat(lsc) != STM_WAIT)
        return;
    func_0055ddc8(lsc);
}

/* LSC_ExecServer: one step of every used object. */
void func_0055d730(void)
{
    uint8_t *p = pool();
    int i;

    for (i = 0; i < LSC_COUNT; i++)
        if (p[i * LSC_SIZE] == 1)
            func_0055e0c0(p + i * LSC_SIZE);
}

/* LSC_Init: clear the pool the first time, count the nesting. */
void func_0055dc88(void)
{
    func_0055db88();
    if (P4_G32(NADX_LSC_INITCNT) == 0) {
        memset(pool(), 0, LSC_COUNT * LSC_SIZE);
        func_0055dc78();
        func_0055dbc0(NULL, NULL);
    }
    P4_G32(NADX_LSC_INITCNT)++;
    func_0055dba8();
}
