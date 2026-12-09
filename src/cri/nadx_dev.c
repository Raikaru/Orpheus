/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native device-layer steps and thunks (subsystem "svm", nadx.h): the file-server pass's device step (0x00558500), the AIXP server's loop over its handles, the
 * ADX critical-section init count, and the thunks and setters around them, written from the retail instructions on the retail data.
 *
 * The device object (0x007A08B0) has a state byte (+1: 0 idle, 1 and 2 a request on the CD or the HDD in flight: the request machines are 0x00558138 and
 * 0x00558320) and is guarded by the word 0x007A08EC, which the server takes with the SVM test-and-set and leaves clear. The game's files come through the host
 * file system, so the device stays idle and the step only takes and drops the guard. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_DEV_OBJ 0x007A08B0u
#define NADX_DEV_GUARD 0x007A08ECu
#define NADX_DEV_LOCK_CD 0x007A08F0u   /* 1: the CD request machine runs under the SVM lock */
#define NADX_DEV_LOCK_HDD 0x007A08F4u  /* the same for the HDD machine */
#define NADX_DEV_TRACE_PREV 0x007A0918u
#define NADX_DEV_TRACE_LAST 0x007A091Cu
#define NADX_DEV_CALLBACK 0x007A1D74u  /* {function, object} words set by func_00559fc0 */
#define NADX_CRS_COUNT 0x00784940u     /* ADXCRS_Init's nesting count */
#define NADX_CRS_LEVEL 0x00784938u
#define NADX_ADXT_VERSION 0x00997030u /* a word that holds the address of the library's version string */
#define NADX_ADXT_VERSTR 0x007C2268u
#define NADX_ADXT_INITCNT 0x00787550u
#define NADX_ADXT_SVRID5 0x00787558u  /* the ids SVM_SetCbSvrId gave the server callbacks of types 5 and 4 */
#define NADX_ADXT_SVRID4 0x00787564u
#define NADX_ADXT_MONO 0x00787560u
#define NADX_ADXT_VSYNC 0x00787568u
#define NADX_ADXT_POOL 0x00787570u
#define NADX_MSG 0x007C0000u
#define NADX_AIXP_OBJ 0x00799978u      /* 4 handles of 620 bytes: the AIXP server's */
#define AIXP_COUNT 4
#define AIXP_SIZE 620

extern int32_t func_005655e8(void *flag);   /* SVM test-and-set: 1 when the flag was clear and is now set */
extern void func_005649d8(void);            /* SVM lock (device type) */
extern void func_00564a50(void);            /* its unlock */
extern int32_t func_00558138(int32_t dev);  /* the CD request machine */
extern int32_t func_00558320(int32_t dev);  /* the HDD request machine */
extern void func_00553b70(void *aixp);      /* one AIXP handle's server step */
extern void func_00556608(void);            /* cvFsExecServer */
extern int32_t func_0055f688(int32_t a, int32_t b);   /* criConfigureVoiceCounts */
extern int32_t func_00539818(void);                    /* ADXCRS lock */
extern int32_t func_00539830(void);                    /* and unlock */
extern void func_0053ad70(void);                       /* ADXERR init */
extern int32_t func_00545c78(void);                    /* ADXSTM_Init */
extern int32_t func_00541d48(void);                    /* ADXSJD_Init */
extern void func_0053b080(void);                       /* ADXF init */
extern void func_005419c0(void);                       /* ADXRNA_Init */
extern void func_005419f0(void);                       /* ADXRNA's error-function entry (an empty function in retail) */
extern void func_0055dc88(void);                       /* LSC_Init */
extern void func_0055dbc0(void *errfn, void *obj);     /* LSC_EntryErrFunc */
extern int32_t func_00565550(void);                    /* SVM_Init */
extern void func_00561870(void);                       /* SJMEM_Init */
extern void func_00562288(void);                       /* SJRBF_Init */
extern void func_00562e90(void);                       /* SJUNI_Init */
extern void func_00564fe8(int32_t type, int32_t id, uint32_t func, uint32_t obj, uint32_t name);   /* SVM_SetCbSvr */
extern int32_t func_00564dd0(int32_t type, uint32_t func, uint32_t obj, uint32_t name);              /* SVM_SetCbSvrId */
extern void func_005497b0(void *freq);                  /* ADXT_SetSvrFreq: the frame count is a guest word; the decomp's re4 twin body types it as a pointer (SJRBF_OBJ *), and every call site of the mirror passes P4_G2H(frames) */
extern void func_0053e9d8(void *obj, void *msg);       /* ADXRNA's error callback */
extern void func_0053e9f0(void *obj, void *msg);       /* LSC's error callback */
extern int32_t func_0053ea30(void *obj);               /* the ADXT server callbacks of SVM */
extern int32_t func_0053ea50(void *obj);
extern int32_t func_0053ea70(void *obj);

/* One step of the device: take the guard; a request in flight (state 1, then 2) runs its machine, under the SVM lock when the lock word says so; the guard is dropped. */
int32_t func_00558500(void)
{
    uint8_t *dev = P4_GPTR(uint8_t, NADX_DEV_OBJ);

    if (func_005655e8(P4_GPTR(void, NADX_DEV_GUARD)) == 0)
        return 1;
    if (S8(dev, 1) == 1) {
        if (P4_G32(NADX_DEV_LOCK_CD) == 1)
            func_005649d8();
        func_00558138((int32_t)P4_H2G(dev));
        if (P4_G32(NADX_DEV_LOCK_CD) == 1)
            func_00564a50();
    }
    if (S8(dev, 1) != 2) {
        P4_G32(NADX_DEV_GUARD) = 0;
        return 0;
    }
    if (P4_G32(NADX_DEV_LOCK_HDD) == 1)
        func_005649d8();
    func_00558320((int32_t)P4_H2G(dev));
    if (P4_G32(NADX_DEV_LOCK_HDD) == 1)
        func_00564a50();
    P4_G32(NADX_DEV_GUARD) = 0;
    return 0;
}

/* The device's two-word trace: the last value becomes the previous one, the argument the last. */
void func_00558988(int32_t value)
{
    P4_G32(NADX_DEV_TRACE_PREV) = P4_G32(NADX_DEV_TRACE_LAST);
    P4_G32(NADX_DEV_TRACE_LAST) = (uint32_t)value;
}

/* A {function, object} pair of the device layer. */
void func_00559fc0(int32_t func, int32_t obj)
{
    P4_G32(NADX_DEV_CALLBACK) = (uint32_t)func;
    P4_G32(NADX_DEV_CALLBACK + 4) = (uint32_t)obj;
}

/* The AIXP server: one step of every used handle (four of them). */
void func_00553fa8(void)
{
    uint8_t *h = P4_GPTR(uint8_t, NADX_AIXP_OBJ);
    int i;

    for (i = 0; i < AIXP_COUNT; i++, h += AIXP_SIZE)
        if (S8(h, 0) == 1)
            func_00553b70(h);
}

/* ADXCRS_Init: counted; the first call clears the level. */
void func_005397b8(void)
{
    if (++P4_G32(NADX_CRS_COUNT) == 1)
        P4_G32(NADX_CRS_LEVEL) = 0;
}

/* The exported entries that retail keeps as thunks. */
int32_t func_005417e0(int32_t a, int32_t b)
{
    return func_0055f688(a, b);   /* criConfigureVoiceCounts */
}

void func_00546e60(void)
{
    func_00556608();   /* cvFsExecServer */
}

/* ADXT_Init: counted; the first call initialises the libraries (critical section, SJ, error reports, stream, decoder, file, renderer, load controller, SVM), registers the error
 * callbacks of the renderer and the load controller and the three server callbacks (type 2 slot 1, then the first free slots of types 4 and 5: their ids are kept), clears the 16
 * handles and the position counters and sets the server frequency to 60. */
void func_0053ea90(void)
{
    P4_G32(NADX_ADXT_VERSION) = NADX_ADXT_VERSTR;
    if (P4_G32(NADX_ADXT_INITCNT) != 0) {
        P4_G32(NADX_ADXT_INITCNT)++;
        return;
    }
    func_005397b8();
    func_00539818();
    func_00562e90();
    func_00562288();
    func_00561870();
    func_0053ad70();
    func_00545c78();
    func_00541d48();
    func_0053b080();
    func_005419c0();
    func_0055dc88();
    func_00565550();
    func_005419f0();
    func_0055dbc0((void *)func_0053e9f0, NULL);
    memset(P4_G2H(NADX_ADXT_POOL), 0, 3200);
    func_00564fe8(2, 1, p4_fn_h2g_sig(func_0053ea50, "ip"), 0, NADX_MSG + 8888u);
    P4_G32(NADX_ADXT_SVRID4) = (uint32_t)func_00564dd0(4, p4_fn_h2g_sig(func_0053ea70, "ip"), 0, NADX_MSG + 8904u);
    P4_G32(NADX_ADXT_SVRID5) = (uint32_t)func_00564dd0(5, p4_fn_h2g_sig(func_0053ea30, "ip"), 0, NADX_MSG + 8920u);
    P4_G32(NADX_ADXT_VSYNC) = 0;
    P4_G32(NADX_ADXT_MONO) = 0;
    func_005497b0(P4_G2H(60u));
    func_00539830();
    P4_G32(NADX_ADXT_INITCNT)++;
}
