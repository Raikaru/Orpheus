/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI SVM (server manager) functions the decomp has no C for, translated from the retail asm.
 *
 * The decomp's src/cri/re4/svm.c owns the callback table (svm_svr_ftbl), the pass counters
 * (svm_exec_cnt) and the lock bookkeeping (svm_lock_level, svm_locking_type) as globals; these
 * functions use those globals by name so the natives and the translated asm see one state. The
 * retail table keeps a third word per slot (a name string, "Unknown" by default) that the decomp
 * model drops; nothing reads it.
 *
 * The lock and unlock callbacks are port state here: retail installs them from the ADXM thread
 * setup (func_00565230 and func_00565248), and the decomp's svm_lock_func is a file-local static.
 */
#include <stdint.h>

/* A slot of the decomp's table (a global of the decomp's svm.c, guest data): the callback is a guest code address and the
 * argument a guest address. */
typedef struct {
    uint32_t func;
    uint32_t obj;
    uint32_t name; /* retail's third word: the name string; the mirror gives the decomp's slot the same shape (config/mirror_fixes.txt) */
} P4SvmSvrFunc;

_Static_assert(sizeof(P4SvmSvrFunc) == 12, "SVM server slot layout");

#ifdef P4_GUEST64
typedef struct {
    uint32_t func; /* a guest code address */
    uint32_t obj;  /* a guest address */
} P4SvmVoidFunc;
#define P4_SVM_VOID_SIG P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)
#define P4_SVM_CALL(cb) ((void (*)(void *))p4_fn_g2h_sig((cb).func, P4_SVM_VOID_SIG))(P4_G2H((cb).obj))
#define P4_SVM_SET(cb, f, o) ((cb).func = p4_fn_h2g_sig((const void *)(f), "vp"), (cb).obj = P4_H2G(o))
#else
typedef struct {
    void (*func)(void *obj);
    void *obj;
} P4SvmVoidFunc;
#define P4_SVM_CALL(cb) ((cb).func((cb).obj))
#define P4_SVM_SET(cb, f, o) ((cb).func = (f), (cb).obj = (o))
#endif

#define P4_SVM_NUM_SVTYPE 8
#define P4_SVM_NUM_SVRFUNC 6

#ifdef P4_GUEST64
/* The 64-bit model: the decomp's globals are guest memory at their retail addresses, not linker symbols (include/p4pc/gmem.h), and a callback pair in
 * it is two guest words. */
#include "p4pc/gmem.h"
#define svm_svr_ftbl ((P4SvmSvrFunc (*)[P4_SVM_NUM_SVRFUNC])P4_G2H(0x00999E20u))
#define svm_exec_cnt ((int32_t *)P4_G2H(0x007B2638u))
#define svm_lock_level P4_GDATA(volatile int32_t, 0x007B2630u)
#define svm_locking_type P4_GDATA(volatile int32_t, 0x007B2634u)
#define svm_lock_func P4_GDATA(P4SvmVoidFunc, 0x0099A0A0u)
#define svm_unlock_func P4_GDATA(P4SvmVoidFunc, 0x0099A0A8u)
#else
extern P4SvmSvrFunc svm_svr_ftbl[P4_SVM_NUM_SVTYPE][P4_SVM_NUM_SVRFUNC];
extern int32_t svm_exec_cnt[P4_SVM_NUM_SVTYPE];
extern volatile int32_t svm_lock_level;
extern volatile int32_t svm_locking_type;
extern P4SvmVoidFunc svm_lock_func;
extern P4SvmVoidFunc svm_unlock_func;
#endif
extern void SVM_CallErr(uint32_t fmt, ...);

/* retail 0x0099A0A0 / 0x0099A0A8: {callback, argument} pairs, the decomp's svm_lock_func / svm_unlock_func (placed there by config/port_symbols_manual.txt) */
#define p4_svm_lock_cb svm_lock_func
#define p4_svm_unlock_cb svm_unlock_func

/* 0x00564888: take the SVM lock of the given type through the installed callback. The type of
 * the outermost lock is remembered for the unlock check. Nothing happens with no callback. */
void func_00564888(int32_t type)
{
    if (p4_svm_lock_cb.func != 0) {
        P4_SVM_CALL(p4_svm_lock_cb);
        if (svm_lock_level == 0) {
            svm_locking_type = type;
        }
        svm_lock_level++;
    }
}

/* 0x005648E8: leave the lock. On the outermost unlock the type must equal the one taken. */
void func_005648e8(int32_t type)
{
    if (p4_svm_unlock_cb.func != 0) {
        svm_lock_level--;
        if (svm_lock_level == 0) {
            if (svm_locking_type != type) {
                SVM_CallErr(P4_H2G("2103102:SVM:svm_unlock:lock type miss match.(type org=%d, type now=%d)"),
                            svm_locking_type, type);
            }
            svm_locking_type = 0;
        }
        P4_SVM_CALL(p4_svm_unlock_cb);
    }
}

/* 0x00565260: run the six callbacks of one server type in order and count the pass. Returns the
 * OR of their results. Retail also flags the type as executing around each call (a word per type
 * at 0x007B2658 that nothing in the decomp reads). */
int32_t SVM_ExecSvrFunc(int32_t svtype)
{
    const P4SvmSvrFunc *p = svm_svr_ftbl[svtype];
    int32_t ret = 0;
    int i;

    for (i = 0; i < P4_SVM_NUM_SVRFUNC; i++, p++) {
        if (p->func != 0) {
            ret |= ((int32_t (*)(void *))p4_fn_g2h_sig(p->func, P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(P4_G2H(p->obj));
        }
    }
    svm_exec_cnt[svtype]++;
    return ret;
}

/* 0x004f0ec0 and 0x004f0ed8: install the lock and the unlock callback (function, argument). The
 * callbacks are the port-side words that func_00564888 and func_005648e8 call. */
void func_00565230(void (*func)(void *obj), void *obj)
{
    P4_SVM_SET(p4_svm_lock_cb, func, obj);
}

void func_00565248(void (*func)(void *obj), void *obj)
{
    P4_SVM_SET(p4_svm_unlock_cb, func, obj);
}
