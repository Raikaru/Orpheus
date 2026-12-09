/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native SVM and the small CRI wrappers around it (subsystem "svm", nadx.h): the server manager that the ADX threads and the vertical-blank code register their
 * callbacks with, written from the retail instructions on the retail data (the callback table of the decomp's svm.c, in guest memory).
 *
 *   server table  0x00999E20: 8 server types x 6 slots x 12 bytes {function, object, name}; a slot is free while its function word is 0
 *   goto-border   0x0099A060: 8 {function, object} pairs, one per type
 *   post-wait     0x0099A0C8: {function, object} called by func_005656f0
 *   pass counts   0x007B2638 (a word per type), executing flags 0x007B2658 (a word per type)
 *   init counts   0x007B262C (SVM), 0x007B1AB4 (the device layer)
 * The callbacks are guest code addresses; an object is a guest address passed on as a host pointer. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_SVM_TABLE 0x00999E20u
#define NADX_SVM_BORDER 0x0099A060u
#define NADX_SVM_POSTWAIT 0x0099A0C8u
#define NADX_SVM_EXEC_CNT 0x007B2638u
#define NADX_SVM_EXEC_FLAG 0x007B2658u
#define NADX_SVM_INITCNT 0x007B262Cu
#define NADX_DEV_INITCNT 0x007B1AB4u
#define NADX_MSG 0x007C0000u
#define SVM_TYPES 8
#define SVM_SLOTS 6
#define SVM_SLOT_SIZE 12
#define NADX_CFG_NVOICE 0x007A93F0u /* criConfigureVoiceCounts: the total, the size of the work, the flag, the two counts */
#define NADX_CFG_SIZE 0x007A93F4u
#define NADX_CFG_SET 0x007A93F8u
#define NADX_CFG_A 0x007A9418u
#define NADX_CFG_B 0x007A941Cu
#define NADX_MFCI_ERRFN 0x007A79A4u /* the MFCI error callback and its object */
#define NADX_MFCI_ERROBJ 0x007A79A8u

extern void func_00564978(void);                 /* SVM lock (type 1) */
extern void func_00564990(void);                 /* SVM unlock */
extern void func_00564b50(const char *msg);      /* the SVM error report, one text */
extern void func_005654a8(void);                 /* SVM's first-init work */
extern int32_t func_00559aa8(void);              /* the device layer's first-init work */
extern void func_00561758(void);                 /* the SJ lock */
extern void func_005617c0(void);                 /* the SJ init count */
extern void func_005617d8(void);                 /* the SJ unlock */
extern void func_005618a0(void);                 /* SJMEM's init */
extern void func_005622b8(void);                 /* SJRBF's init */
extern void func_00562ec0(void);                 /* SJUNI's init */
extern int func_00541760(const char *format, ...);   /* the ADX error report (printf-like) */

typedef struct {
    uint32_t func;
    uint32_t obj;
    uint32_t name;
} SvmSlot;

_Static_assert(sizeof(SvmSlot) == SVM_SLOT_SIZE, "SVM slot");

static SvmSlot *table(uint32_t type)
{
    return P4_GPTR(SvmSlot, NADX_SVM_TABLE) + type * SVM_SLOTS;
}

static void err1(uint32_t off)
{
    func_00564b50((const char *)P4_G2H(NADX_MSG + off));
}

/* The default name of a slot registered without one. */
#define SVM_DEFAULT_NAME (NADX_MSG + 0x6DF0u)

/* ---------------------------------------------------------------- the server table */

/* SVM_SetCbSvr (inner): the first free slot of a server type takes the callback; its index, or -1 for a bad type or a full table (reported). */
int32_t func_00564e38(int32_t type, int32_t func, int32_t obj, int32_t name)
{
    SvmSlot *t;
    int32_t i;

    if ((uint32_t)type >= SVM_TYPES) {
        p3nat_cover("SVM SetCbSvr: bad server type");
        err1(0x6DC8);
        return -1;
    }
    t = table((uint32_t)type);
    for (i = 0; i < SVM_SLOTS && t[i].func != 0; i++)
        ;
    if (i == SVM_SLOTS) {
        p3nat_cover("SVM SetCbSvr: the table of the type is full");
        err1(0x6DF8);
        return -1;
    }
    t[i].func = (uint32_t)func;
    t[i].obj = (uint32_t)obj;
    t[i].name = name != 0 ? (uint32_t)name : SVM_DEFAULT_NAME;
    return i;
}

/* The same under the SVM lock. */
int32_t func_00564dd0(int32_t type, int32_t func, int32_t obj, int32_t name)
{
    int32_t r;

    func_00564978();
    r = func_00564e38(type, func, obj, name);
    func_00564990();
    return r;
}

/* SVM_SetCbSvrId: the callback goes into slot `id` of the type (an occupied slot is reported and overwritten). */
void func_00565058(int32_t type, int32_t id, int32_t func, int32_t obj, int32_t name)
{
    SvmSlot *s;

    if ((uint32_t)id >= SVM_SLOTS) {
        err1(0x6E70);
        return;
    }
    if ((uint32_t)type >= SVM_TYPES) {
        err1(0x6E98);
        return;
    }
    s = &table((uint32_t)type)[id];
    if (s->func != 0) {
        p3nat_cover("SVM SetCbSvrId: an occupied slot overwritten");
        err1(0x6EC0);
    }
    s->func = (uint32_t)func;
    s->obj = (uint32_t)obj;
    s->name = name != 0 ? (uint32_t)name : SVM_DEFAULT_NAME;
}

/* SVM_SetCbGotoBorder: the type's goto-border callback, under the lock. */
void func_00565158(int32_t type, int32_t func, int32_t obj)
{
    uint32_t *pair = P4_GPTR(uint32_t, NADX_SVM_BORDER + 8u * (uint32_t)type);

    func_00564978();
    p3nat_cover("SVM SetCbGotoBorder");
    pair[0] = (uint32_t)func;
    pair[1] = (uint32_t)obj;
    func_00564990();
}

/* SVM_ExecSvrFunc: run the callbacks of a server type in slot order, each between the type's executing flag set and cleared; the OR of their results.
 * The pass is counted. */
int32_t func_00565260(int32_t type)
{
    const SvmSlot *t = table((uint32_t)type);
    uint32_t *flag = P4_GPTR(uint32_t, NADX_SVM_EXEC_FLAG) + type;
    int32_t ret = 0;
    int i;

    for (i = 0; i < SVM_SLOTS; i++) {
        if (t[i].func != 0) {
            *flag = 1;
            ret |= ((int32_t(*)(void *))p4_fn_g2h_sig(t[i].func, P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(P4_G2H(t[i].obj));
            *flag = 0;
        }
    }
    P4_GPTR(int32_t, NADX_SVM_EXEC_CNT)[type]++;
    return ret;
}

/* SVM_Init: the first call does the work, every call is counted; returns the count. */
int32_t func_00565550(void)
{
    if (P4_G32(NADX_SVM_INITCNT) == 0)
        func_005654a8();
    return (int32_t)++P4_G32(NADX_SVM_INITCNT);
}

/* The post-wait callback ({function, object} at 0x0099A0C8), when set. */
int32_t func_005656f0(void)
{
    uint32_t *cb = P4_GPTR(uint32_t, NADX_SVM_POSTWAIT);

    if (cb[0] == 0)
        return 0;
    p3nat_cover("SVM post-wait callback ran");
    return ((int32_t(*)(void *))p4_fn_g2h_sig(cb[0], P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(P4_G2H(cb[1]));
}

/* The device layer's init count: the first call does the work. */
int32_t func_005642d0(void)
{
    if (P4_G32(NADX_DEV_INITCNT) == 0)
        func_00559aa8();
    return (int32_t)++P4_G32(NADX_DEV_INITCNT);
}

/* ---------------------------------------------------------------- small wrappers */

/* The error report of an unsupported call: one text each. */
void func_005617f0(const char *msg)
{
    func_00564b50(msg);
}

void func_00561800(void)
{
    func_005617f0((const char *)P4_G2H(NADX_MSG + 26624u));
}

void func_00561808(void)
{
    func_005617f0((const char *)P4_G2H(NADX_MSG + 26624u));
}

/* The SJ libraries' init wrappers: the lock, the init count, the library's own init, the unlock. */
void func_00561870(void)
{
    func_00561758();
    func_005617c0();
    func_005618a0();
    func_005617d8();
}

void func_00562288(void)
{
    func_00561758();
    func_005617c0();
    func_005622b8();
    func_005617d8();
}

void func_00562e90(void)
{
    func_00561758();
    func_005617c0();
    func_00562ec0();
    func_005617d8();
}

/* criConfigureVoiceCounts(a, b): the renderer's voice counts (a stereo and b mono voices: 2a + b of at most 32), and the work they need (16640 bytes a voice).
 * 1 when accepted; a negative count or too many voices is reported. */
int32_t func_0055f688(int32_t a, int32_t b)
{
    int32_t total;

    if (a < 0) {
        p3nat_cover("criConfigureVoiceCounts: refused");
        func_00541760((const char *)P4_G2H(NADX_MSG + 25240u), a);
        return 0;
    }
    if (b < 0) {
        func_00541760((const char *)P4_G2H(NADX_MSG + 25288u), b);
        return 0;
    }
    total = 2 * a + b;
    if (total >= 33) {
        func_00541760((const char *)P4_G2H(NADX_MSG + 25336u), 32);
        return 0;
    }
    p3nat_cover("criConfigureVoiceCounts: accepted");
    P4_G32(NADX_CFG_A) = (uint32_t)a;
    P4_G32(NADX_CFG_B) = (uint32_t)b;
    P4_G32(NADX_CFG_SIZE) = (uint32_t)(total * 65 * 256);
    P4_G32(NADX_CFG_SET) = 1;
    P4_G32(NADX_CFG_NVOICE) = (uint32_t)total;
    return 1;
}

/* A renderer voice's byte +0x5b: set unless the voice counts were configured with none to set it for. */
void func_00560db8(void *rna, int32_t v)
{
    if (P4_G32(NADX_CFG_SET) != 1 || (int32_t)P4_G32(NADX_CFG_NVOICE) > 0)
        S8(rna, 91) = (int8_t)v;
}

/* The MFCI error callback and its object. */
void func_0055e378(int32_t func, int32_t obj)
{
    P4_G32(NADX_MFCI_ERRFN) = (uint32_t)func;
    P4_G32(NADX_MFCI_ERROBJ) = (uint32_t)obj;
}
