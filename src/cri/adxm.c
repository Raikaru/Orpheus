/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI ADXM (thread server) functions the decomp has no C for, translated from the retail asm
 * (0x0053F880..0x004cc218) and checked instruction by instruction against it.
 *
 * ADXM_Setup (0x004cc218) turns the SVM into a threaded server: it saves the caller's thread
 * priority, creates four kernel threads (an idle counter thread, a file-system/main server thread,
 * a vsync-type thread and a reserve thread), installs the SVM lock callbacks and the border hook.
 * ADXM data is read and written at its retail addresses; the priorities live at 0x00788650.. (see
 * ADXM_Setup for the defaults). The kernel calls are the retail libkernl entry points
 * (func_00502f60 CreateThread, func_005042a0 StartThread, func_00502ff0 ChangeThreadPriority,
 * func_00503050 GetThreadId, func_00503060 ReferThreadStatus, func_005030d0 SuspendThread,
 * func_005030f0 ResumeThread, func_00502fa0 ExitThread, ...), which src/platform/kernel_thread.c
 * provides.
 *
 * The thread bodies end each pass with ADXM_WaitVsync (SleepThread). The two debug writes to the GS
 * background colour (0x120000e0, guarded by the profile word 0x00719ab4) are left out: that
 * register is not mapped on the host.
 */
#include <stdint.h>
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
void func_00540098(void);
void func_00540570(void (*func)(void *obj, const char *msg), void *obj);

#define M32(a) (*(volatile int32_t *)P4_G2H(a))
#define M16(a) (*(volatile uint16_t *)P4_G2H(a))
#define M64(a) (*(volatile uint64_t *)P4_G2H(a))

/* ThreadParam (guest layout, as kernel_thread.c reads it): the function is a guest code address, the stack and gp guest addresses. */
typedef struct {
    int32_t status;
    uint32_t function;
    uint32_t stack;
    int32_t stack_size;
    uint32_t gp;
    int32_t init_priority;
    int32_t cur_priority;
    uint32_t attr;
    uint32_t option;
} AdxmThreadParam;

_Static_assert(sizeof(AdxmThreadParam) == 36, "ThreadParam layout");

extern int32_t func_00502f60(void *param);                  /* CreateThread */
extern int32_t func_00502fa0(void);                          /* ExitThread */
extern int32_t func_00502ff0(int32_t id, int32_t prio);      /* ChangeThreadPriority */
extern int32_t func_00503050(void);                          /* GetThreadId */
extern int32_t func_00503060(int32_t id, void *status);      /* ReferThreadStatus */
extern int32_t func_00503070(int32_t id, void *status);      /* iReferThreadStatus */
extern int32_t func_00503090(int32_t id);                    /* WakeupThread */
extern int32_t func_005030d0(int32_t id);                    /* SuspendThread */
extern int32_t func_005030f0(int32_t id);                    /* ResumeThread */
extern int32_t func_00504028(int32_t id);
extern int32_t func_005042a0(int32_t id, uint32_t arg);         /* StartThread */
extern int32_t func_00503080(void);                          /* SleepThread */
extern int32_t func_005653d8(void);                          /* SVM_ExecSvrFunc, vsync-type thread */
extern int32_t func_005653f0(void);                          /* SVM_ExecSvrFunc, fs/main server thread */
extern int32_t func_00565420(void);
extern int32_t func_00565450(void);
extern void func_00565158(int32_t svtype, uint32_t func, uint32_t obj); /* SVM_SetCbGotoSvrBorder */
extern void func_00565230(void *func, void *obj);            /* SVM lock callback */
extern void func_00565248(void *func, void *obj);            /* SVM unlock callback */
extern void func_00564b50(const char *msg);                  /* SVM error report */
extern void func_00565550(void);                             /* SVM_Init */
extern int32_t func_00540550(void);                          /* ADXM_IsSetupThrd */
void func_00540098(void);
void func_00541510(void);
void func_005414e0(void);
void func_00540f60(void);

#define ADXM_PRIO_LOCK 0x00788650
#define ADXM_PRIO_IDLE 0x00788654
#define ADXM_PRIO_FS 0x0078865C
#define ADXM_PRIO_T3 0x00788660
#define ADXM_PRIO_MAIN 0x00788664   /* Persona 4: 0x007199b4 */
#define ADXM_PRIO_VSYNC 0x00788668
#define ADXM_INIT_CNT 0x00788644
#define ADXM_LOCK_CNT 0x00788680
#define ADXM_TID_IDLE 0x007886D8
#define ADXM_TID_FS 0x007886E0
#define ADXM_TID_T3 0x007886E4
#define ADXM_TID_VSYNC 0x007886EC
#define ADXM_TID_RESERVE 0x007886F0
#define ADXM_MAIN_TID 0x007886E8
#define ADXM_SAVED_PRIO 0x0078FF70
#define ADXM_SAVED_TID 0x0078FF74
#define ADXM_MAIN_PRIO 0x0078FF78
#define ADXM_GP 0x007D2CF0

/* 0x00540560: the ADXM is set up (init count > 0). */
int32_t func_00540560(void)
{
    return M32(ADXM_INIT_CNT) != 0;
}

/* 0x0053F880: -1 selects a server type from the setup state: 2 when set up, else 1. */
int32_t func_0053f880(int32_t type)
{
    if (type == -1) {
        type = (func_00540560() ^ 1) ? 1 : 2;
    }
    return type;
}

/* 0x00540118 suspend a thread unless it is already suspended (status 8) or waiting and suspended
 * (12). Thread status values are the libkernl ones: 1 run, 2 ready, 4 wait, 8 suspend, 12 both,
 * 16 dormant. */
int32_t func_00540118(int32_t tid)
{
    int32_t st[16];
    int32_t ret = 0;

    if (tid != 0) {
        func_00503060(tid, st);
        if (st[0] != 8 && st[0] != 12) {
            ret = func_005030d0(tid);
        }
    }
    return ret;
}

/* 0x005400B0 resume a thread that is suspended (status 8 or 12). */
int32_t func_005400b0(int32_t tid)
{
    int32_t st[16];
    int32_t ret = 0;

    if (tid != 0) {
        func_00503060(tid, st);
        if (st[0] == 8 || st[0] == 12) {
            ret = func_005030f0(tid);
        }
    }
    return ret;
}

/* 0x0053FFF8 interrupt-context wake of a waiting thread (status 4 or 12) through func_00504028,
 * after iReferThreadStatus. */
void func_0053fff8(int32_t tid)
{
    int32_t st[16];

    if (tid != 0) {
        func_00503070(tid, st);
        if (st[0] == 4 || st[0] == 12) {
            func_00504028(tid);
        }
    }
}

/* 0x00540048 wake a waiting thread (status 4 or 12) with WakeupThread. */
void func_00540048(int32_t tid)
{
    int32_t st[16];

    if (tid != 0) {
        func_00503060(tid, st);
        if (st[0] == 4 || st[0] == 12) {
            func_00503090(tid);
        }
    }
}

/* 0x0053F8B8 SVM lock callback: the outermost lock raises the caller to the ADXM lock priority
 * (remembering the old one and its thread) and resumes the idle thread. */
void func_0053f8b8(void)
{
    if (M32(ADXM_LOCK_CNT) == 0) {
        int32_t tid = func_00503050();

        M32(ADXM_SAVED_PRIO) = func_00502ff0(tid, M32(ADXM_PRIO_LOCK));
        M32(ADXM_SAVED_TID) = tid;
        func_005400b0(M32(ADXM_TID_IDLE));
    }
    M32(ADXM_LOCK_CNT) = M32(ADXM_LOCK_CNT) + 1;
}

/* 0x0053F940 SVM unlock callback: the outermost unlock suspends the idle thread and restores the
 * caller's priority. */
void func_0053f940(void)
{
    M32(ADXM_LOCK_CNT) = M32(ADXM_LOCK_CNT) - 1;
    if (M32(ADXM_LOCK_CNT) == 0) {
        func_00540118(M32(ADXM_TID_IDLE));
        func_00502ff0(func_00503050(), M32(ADXM_SAVED_PRIO));
    }
    if (M32(ADXM_LOCK_CNT) < 0) {
        M32(ADXM_LOCK_CNT) = 0;
    }
}

/* 0x0053F9B0 ADXM goto-border: with the server thread `tid` at the ADXM lock priority, wake it and
 * resume it until the border flag (0x00788684) clears; about 200 million tries, then the
 * error text at 0x758910. The thread's priority is set to `prio` afterwards. */
void func_0053f9b0(int32_t tid, int32_t prio)
{
    int32_t n;

    if (tid == 0) {
        return;
    }
    M32(0x00788684) = 1;
    func_00502ff0(tid, M32(ADXM_PRIO_LOCK));
    for (n = 0;;) {
        int32_t over;
        int32_t flag;

        func_00540048(tid);
        func_005400b0(tid);
        over = (0xbebc1ff < n);
        flag = M32(0x00788684);
        n++;
        if (flag == 0) {
            break;
        }
        if (!over) {
            continue;
        }
        func_00564b50((const char *)P4_G2H(0x007C24F0u));
        break;
    }
    func_00502ff0(tid, prio);
}

/* 0x004cb728, 0x004cb750: goto-border for the vsync-type and the reserve thread. */
void func_0053fa98(void)
{
    func_0053f9b0(M32(ADXM_TID_VSYNC), M32(ADXM_PRIO_VSYNC));
}

void func_0053fac0(void)
{
    func_0053f9b0(M32(ADXM_TID_RESERVE), M32(0x0078866C));
}

/* 0x0053FAE8: idle counter. */
void func_0053fae8(void)
{
    M64(0x007886A0) = M64(0x007886A0) + 1;
}

/* 0x0053FB00 idle thread: count until its exit word (0x007886F8) is set, then flag it done
 * (0x00788700) and exit. The host scheduler switches threads only at kernel calls, so each count
 * goes through GetThreadId; retail relied on preemption. */
void func_0053fb00(void)
{
    if (M64(0x007886F8) == 0) {
        do {
            func_0053fae8();
            func_00503050();
        } while (M64(0x007886F8) == 0);
    }
    M64(0x00788700) = 1;
    func_00502fa0();
}

/* 0x0053FBF0 server thread (file system and main servers): each pass suspends the vsync-type
 * thread, runs the file-system server once per frame, resumes the reserve thread when threaded,
 * then runs the SVM server functions (flag 0x00788688 set around them) and waits for vsync. */
void func_0053fbf0(void)
{
    if (M64(0x00788718) == 0) {
        do {
            func_00540118(M32(0x007886EC));
            if (M32(0x00788768) == 0) {
                func_00541510();
            }
            M32(0x00788768) = 0;
            if (func_00540550() == 1) {
                func_00540118(M32(0x007886F0));
            }
            func_00540f60();
            M32(0x00788688) = 1;
            func_005653f0();
            M32(0x00788688) = 0;
            func_00540098();
        } while (M64(0x00788718) == 0);
    }
    func_00502fa0();
}

/* 0x0053FCF8 third server thread: runs the SVM server functions of its type each pass (flag
 * 0x00788690 set around them), then waits for vsync. */
void func_0053fcf8(void)
{
    if (M64(0x00788728) == 0) {
        do {
            M32(0x00788690) = 1;
            func_00565420();
            M32(0x00788690) = 0;
            if (M64(0x00788728) != 0) {
                break;
            }
            func_00540098();
        } while (M64(0x00788728) == 0);
    }
    func_00502fa0();
}

/* 0x0053FDE8 vsync-type thread: runs the SVM vsync server functions (flag 0x00788694), then, unless
 * they asked to stop, services the border handshake with the server thread. */
void func_0053fde8(void)
{
    if (M64(0x00788738) == 0) {
        do {
            int32_t stop;

            M64(0x007886C0) = M64(0x007886C0) + 1;
            M32(0x00788694) = 1;
            stop = func_00565450();
            M32(0x00788694) = 0;
            if (M32(0x00788684) == 1) {
                M32(0x00788684) = 0;
                func_00540098();
            }
            if (stop == 0) {
                if (func_00540550() == 1) {
                    int32_t tid = M32(0x007886F0);

                    if (func_005400b0(tid) == M32(0x007886F0)) {
                        func_00540048(M32(0x007886F0));
                    }
                }
                if (M32(0x00788684) != 1) {
                    func_00541510();
                    M32(0x00788768) = 1;
                }
                func_00540098();
            }
        } while (M64(0x00788738) == 0);
    }
    M64(0x00788740) = 1;
    func_00502fa0();
}

/* One ADXM thread: parameters as the retail code fills them (entry, stack, size, gp, initial
 * priority = the caller's priority saved by ADXM_Setup). Returns the thread id. */
static int32_t adxm_create(void *entry, uint32_t stack, int32_t size, int32_t *id_slot)
{
    AdxmThreadParam p = {0};

    p.function = p4_fn_h2g_sig(entry, "vi");   /* a thread entry: its argument is an integer word */
    p.stack = stack;
    p.stack_size = size;
    p.gp = ADXM_GP;
    p.init_priority = M32(ADXM_MAIN_PRIO);
    *id_slot = func_00502f60(&p);
    func_005042a0(*id_slot, 0);
    return *id_slot;
}

/* 0x00540178: idle thread (2 KiB stack), started then suspended. */
void func_00540178(void)
{
    int32_t *slot = (int32_t *)P4_G2H(ADXM_TID_IDLE);

    adxm_create((void *)func_0053fb00, 0x00788770, 2048, slot);
    if (*slot != 0) {
        func_00540118(*slot);
    }
    func_00502ff0(*slot, M32(ADXM_PRIO_IDLE));
}

/* 0x005402D8: server thread (4 KiB stack). */
void func_005402d8(void)
{
    int32_t *slot = (int32_t *)P4_G2H(ADXM_TID_FS);

    adxm_create((void *)func_0053fbf0, 0x00789F70, 4096, slot);
    func_00502ff0(*slot, M32(ADXM_PRIO_FS));
}

/* 0x00540360: third server thread (4 KiB stack). */
void func_00540360(void)
{
    int32_t *slot = (int32_t *)P4_G2H(ADXM_TID_T3);

    adxm_create((void *)func_0053fcf8, 0x0078AF70, 4096, slot);
    func_00502ff0(*slot, M32(ADXM_PRIO_T3));
}

/* 0x005403E8: vsync-type thread (8 KiB stack), started then suspended. */
void func_005403e8(void)
{
    int32_t *slot = (int32_t *)P4_G2H(ADXM_TID_VSYNC);

    adxm_create((void *)func_0053fde8, 0x0078BF70, 8192, slot);
    func_00502ff0(*slot, M32(ADXM_PRIO_VSYNC));
    func_00540118(*slot);
}

/* 0x004cc218 ADXM_Setup(prm): first call initialises the SVM, installs the ADXM lock/unlock
 * callbacks, clears two word pairs at 0x00997038/0x00997040, loads the priorities (defaults 1, 8,
 * 16, 18, 24, 25 at 0x00788650, +4, +0xc, +0x10, +0x14, +0x18, or from prm: +0, +4, +8, +0xc,
 * +0x10 for [0x14], +0x14 for [0x18]), saves the caller's priority, creates the four threads and
 * hooks the border handler on server type 6. Every call counts. */
void func_00540588(int32_t *prm)
{
    int32_t st[16];
    int32_t tid;

    M32(0x0078869C) = 0;
    if (M32(ADXM_INIT_CNT) == 0) {

        func_00565550();
        func_00565230((void *)func_0053f8b8, 0);
        func_00565248((void *)func_0053f940, 0);
        M32(0x0099703C) = 0;
        M32(0x00997038) = 0;
        M32(0x00997044) = 0;
        M32(0x00997040) = 0;
        if (prm == 0) {
            M32(0x00788668) = 25;
            M32(ADXM_PRIO_MAIN) = 24;
            M32(0x00788650) = 1;
            M32(0x00788654) = 8;
            M32(0x0078865C) = 16;
            M32(0x00788660) = 18;
        } else {
            M32(ADXM_PRIO_MAIN) = prm[4];
            M32(0x00788650) = prm[0];
            M32(0x00788654) = prm[1];
            M32(0x0078865C) = prm[2];
            M32(0x00788660) = prm[3];
            M32(0x00788668) = prm[5];
        }
        tid = func_00503050();
        M32(ADXM_MAIN_TID) = tid;
        func_00503060(tid, st);
        M32(ADXM_MAIN_PRIO) = st[6];
        func_00540178();
        func_005402d8();
        func_00540360();
        func_005403e8();
        func_00502ff0(M32(ADXM_MAIN_TID), M32(ADXM_PRIO_MAIN));
        func_00565158(6, p4_fn_h2g_sig((const void *)func_0053fa98, "v"), 0);
    }
    M32(ADXM_INIT_CNT) = M32(ADXM_INIT_CNT) + 1;
}

extern void func_005651f0(void (*func)(void *obj, const char *msg), void *obj);   /* SVM_SetCbErr */

/* 0x00540570: ADXM_SetCbErr, a tail call to the SVM error-callback setter. */
void p3dup_func_00540570(void (*func)(void *obj, const char *msg), void *obj)
{
    func_005651f0(func, obj);
}

/* 0x00540098: sleep the calling thread until woken (the thread loops' vsync wait). */
void p3dup_func_00540098(void)
{
    func_00503080();
}

/* 0x004cd1a0: call the registered server callback (function at 0x00997040, argument at +4). */
void p3dup_func_00541510(void)
{
    void (*cb)(void *) = (void (*)(void *))p4_fn_g2h_sig(M32(0x00997040), P4_SIG(1, 0, 1, 0, 0, 0, 0, 0));

    if (cb != 0) {
        cb((void *)P4_G2H(M32(0x00997044)));
    }
}

/* 0x00540F60: complete the ADXM_WaitVsync handshake: when the caller armed 0x0078869C and its
 * thread (0x007886E8) is waiting, wake it and clear the word. */
void func_00540f60(void)
{
    int32_t st[16];

    if (M32(0x0078869C) == 1) {
        func_00503060(M32(0x007886E8), st);
        if (st[0] == 4 || st[0] == 12) {
            if (func_00503090(M32(0x007886E8)) == M32(0x007886E8)) {
                M32(0x0078869C) = 0;
            }
        }
    }
}

extern int32_t func_005653c0(void);                          /* SVM_ExecSvrFunc, type 0..7 */
extern int32_t func_00565408(void);
extern int32_t func_00565438(void);
extern int32_t func_00565468(void);
extern void func_005656c0(void);
extern void func_005656f0(void);
extern void ADXM_WaitVsync(void);

/* 0x0053F768: run the eight server types one after the other, in type order. */
int32_t func_0053f768(void)
{
    func_005653c0();
    func_005653d8();
    func_005653f0();
    func_00565408();
    func_00565420();
    func_00565438();
    func_00565450();
    func_00565468();
    return 0;
}

/* 0x0053F6D0: the vsync-side server pass. Server mode 2 (threaded) runs type 0; mode 3 runs types 0
 * to 3 and the main type (5); mode 1 and anything else run nothing. */
int32_t func_0053f6d0(void)
{
    int32_t mode = func_0053f880(M32(0x00788630));

    if (mode == 2) {
        func_005653c0();
    } else if (mode == 3) {
        func_005653c0();
        func_005653d8();
        func_005653f0();
        func_00565408();
        func_00565438();
    }
    return 0;
}

/* 0x0053F640: the main-loop server pass by mode: 1 runs every type (0x0053F768), 2 the main type
 * (5), 3 types 6 and 7. */
int32_t func_0053f640(void)
{
    int32_t mode = func_0053f880(M32(0x00788630));

    if (mode == 1) {
        func_0053f768();
    } else if (mode == 2) {
        func_00565438();
    } else if (mode == 3) {
        func_00565450();
        func_00565468();
    }
    return 0;
}

/* 0x00540ED8: after a vsync, wake the vsync-type thread (0x007886EC) and, when the ADXM setup is
 * threaded, the second one (0x007886F0): a thread func_005400b0 reports as just resumed is woken. */
void func_00540ed8(void)
{
    if (func_005400b0(M32(0x007886EC)) == M32(0x007886EC)) {
        func_00540048(M32(0x007886EC));
    }
    if (func_00540550() == 1 && func_005400b0(M32(0x007886F0)) == M32(0x007886F0)) {
        func_00540048(M32(0x007886F0));
    }
}

/* 0x004cd170: call the registered vsync callback (function at 0x00997038, argument at +4). */
void p3dup_func_005414e0(void)
{
    void (*cb)(void *) = (void (*)(void *))p4_fn_g2h_sig(M32(0x00997038), P4_SIG(1, 0, 1, 0, 0, 0, 0, 0));

    if (cb != 0) {
        cb((void *)P4_G2H(M32(0x0099703C)));
    }
}

/* 0x004ccc98: the vsync server entry: the SVM lock pair brackets waking the threads, the vsync
 * callback and the WaitVsync handshake. */
void func_00541008(void)
{
    func_005656c0();
    func_00540ed8();
    func_005414e0();
    ADXM_WaitVsync();
    func_005656f0();
}

/* 0x00540D80: the ADXM vsync interrupt body. Counts the vsync (0x00787568); unless it is already
 * running (0x0078875C), marks the pass, resumes the server threads whose loop is not already in
 * progress (0x00788688, 0x00788690, and with the threaded setup 0x0078868C) and counts the pass
 * (64-bit, 0x007886D0); runs the vsync-side server pass; then forwards `arg` to the user callback
 * at 0x00788760 and returns its result (0 with none). */
int32_t func_00540d80(int32_t arg)
{
    M32(0x00787568) = M32(0x00787568) + 1;
    if (M32(0x0078875C) == 0) {
        M32(0x0078875C) = 1;
        if (M32(0x00788644) > 0) {
            if (M32(0x00788688) != 1) {
                func_0053fff8(M32(0x007886E0));
            }
            if (M32(0x00788690) != 1) {
                func_0053fff8(M32(0x007886E4));
            }
            if (func_00540550() == 1 && M32(0x0078868C) != 1) {
                func_0053fff8(M32(0x007886DC));
            }
            M64(0x007886D0) = M64(0x007886D0) + 1;
        }
        func_0053f6d0();
        M32(0x0078875C) = 0;
    }
    if (M32(0x00788760) == 0) {
        return 0;
    }
    return ((int32_t (*)(int32_t))p4_fn_g2h_sig(M32(0x00788760), P4_SIG(1, 0, 0, 0, 0, 0, 0, 0)))(arg);
}
