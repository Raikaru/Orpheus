/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI init-path functions translated from the retail asm and checked against it: the ADXPS2 setup
 * that registers the CVFS devices, the ADX library teardown wrapper, the AIX player/library init
 * (the per-vsync server callbacks and their handle loops), the debug printf, and small
 * configuration setters. Boot path: kwlnInitSubsystems -> sdkSndInit / func_00547668.
 *
 * Retail data is read and written at its retail address; calls to retail functions use the
 * func_XXXXXXXX names the generator binds to the native (config/native_names.txt) or to a trap.
 */
#include <stdarg.h>
#include <stdint.h>
#include "p4pc/platform.h"
#include <stdio.h>
#include <string.h>
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
void func_00547650(void *obj, const char *msg);
uint32_t func_00552658(void);
void func_00555570(void *h);

#define M32(a) (*(volatile int32_t *)P4_G2H(a))
#define M8(a) (*(volatile uint8_t *)P4_G2H(a))
#define W32(p, off) (*(volatile int32_t *)((uint8_t *)(p) + (off)))   /* a word of an object by host pointer */

extern void func_0053ae08(const char *msg);                          /* ADX error report */
extern void func_00557198(void *func, void *obj);                    /* cvFsEntryErrFunc */
extern int32_t func_00555b10(char *name, int32_t getif, int32_t a); /* cvFsAddDev (the native, src/cri/nadx_cvfs.c: the name is a host pointer, the interface getter a guest word) */
extern void func_00555e48(const char *name);                         /* cvFsSetDefDev */
extern int32_t func_005655e8(int32_t *flag);                         /* SVM test-and-set */
extern void func_005649a8(void);                                     /* SVM lock */
extern void func_00564a20(void);                                     /* SVM unlock */
extern void func_0055e318(void *obj);                                /* mfCi object step */
extern int8_t func_00557d20(int32_t req);                            /* dvCi request status (an s8 leaf in the decomp) */
extern void func_00557ae0(int32_t req);                              /* dvCi request release */
void *func_00559d78(void);                                           /* dvCiGetInterface */
void *func_0055e1c0(void);                                           /* mfCiGetInterface */
extern void func_00521408(void *dst, int32_t c, uint32_t n);         /* memset */
extern void func_00564fe8(int32_t svtype, int32_t id, uint32_t func, uint32_t obj, uint32_t name);   /* SVM_SetCbSvr: func a guest code address, obj and name guest words */
extern int32_t func_00564dd0(int32_t svtype, uint32_t func, uint32_t obj, uint32_t name);              /* SVM_SetCbSvrId */
extern int32_t func_00564ef8(int32_t svtype, int32_t id);
extern void func_00564978(void);                                     /* SVM_Lock */
extern void func_00564990(void);                                     /* SVM_Unlock */
extern void func_0053ea90(void);                                     /* ADXT_Init */
extern void ADXT_Finish(void);
#ifdef P4_GUEST64
#include "p4pc/gmem.h"
#define adxt_init_cnt P4_GDATA(int32_t, 0x00787550u) /* the decomp's global at its retail address: guest memory, not a linker symbol */
#else
extern int32_t adxt_init_cnt;
#endif
extern int32_t func_005288c8(char *buf, const char *fmt, va_list ap); /* vsprintf */
extern void func_00505e48(const char *text);                         /* printf */
extern uint32_t func_00524388(const char *s);                        /* strlen */

/* 0x00547650: CVFS device error callback: forwards the message (second argument) to the ADX error
 * path. */
void p3dup_func_00547650(void *obj, const char *msg)
{
    func_0053ae08(msg);
}

/* 0x0055B5F0: dvCi read mode: byte 0, 1 and 2 of the mode record at 0x007A2A70 and the word at
 * 0x007A2A74. */
void func_0055b5f0(int32_t a0, int32_t a1, int32_t a2, int32_t a3)
{
    M8(0x007A2A70) = (uint8_t)a0;
    M8(0x007A2A71) = (uint8_t)a1;
    M8(0x007A2A72) = (uint8_t)a2;
    M32(0x007A2A74) = a3;
}

/* 0x0055B610: dvCi root directory (record at 0x007A2A80). NULL clears it. A path that does not
 * start with / or \ gets the two-byte prefix at 0x007C4E30 first. A trailing / or \ is cut. */
void func_0055b610(const char *path)
{
    char *root = (char *)P4_G2H(0x007A2A80);

    if (path == 0) {
        root[0] = 0;
        return;
    }
    if (path[0] != '/' && path[0] != '\\') {
        root[0] = M8(0x007C4E30);
        root[1] = M8(0x007C4E31);
    } else {
        root[0] = 0;
    }
    strcat(root, path);
    if (path[func_00524388(path) - 1] == '/' || path[func_00524388(path) - 1] == '\\') {
        root[func_00524388(root) - 1] = 0;
    }
}

/* 0x00547668 ADXPS2 setup(prm): register the memory-file device MFS and the disc device CDV with
 * the CVFS, make CDV the default, and pass the read mode and root directory from prm
 * (+8, +0xc, +0x10, +4 for the mode, +0 for the root) or zeros. The two memcpy(x, x, n) calls on
 * 0x00793AD8 and 0x00793AE8 that retail starts with copy a block onto itself and are left out. */
void func_00547668(int32_t *prm)
{
    func_00557198((void *)func_00547650, 0);
    func_00555b10((char *)P4_G2H(0x007C26F0u), p4_fn_h2g_sig((const void *)func_0055e1c0, "p"), 0);
    func_00557198((void *)func_00547650, 0);
    func_00555b10((char *)P4_G2H(0x007C26F8u), p4_fn_h2g_sig((const void *)func_00559d78, "p"), 0);
    func_00555e48((const char *)P4_G2H(0x007C26F8u));
    if (prm != 0) {
        func_0055b5f0(prm[2], prm[3], prm[4], prm[1]);
        func_0055b610((const char *)P4_G2H(prm[0]));
        return;
    }
    func_0055b5f0(0, 0, 0, 0);
    func_0055b610(0);
}

/* 0x004d8830: clear the 0x3c0-byte table at 0x00793B80. */
void func_0054cba0(void)
{
    func_00521408((void *)P4_G2H(0x00793B80), 0, 0x3c0);
}

/* 0x0053EC20: the ADX library finish: the last release also brackets the teardown with the
 * "not busy" word at 0x007A114C (0 while tearing down, 1 after). ADXT_Finish is the counted
 * finish itself (decomp re4/adx_inis.c, same module order as retail). */
void func_0053ec20(void)
{
    if (adxt_init_cnt == 1) {
        M32(0x007A114C) = 0;
        ADXT_Finish();
        M32(0x007A114C) = 1;
    } else {
        ADXT_Finish();
    }
}

/* 0x00541760: ADX debug printf: formats with vsprintf into a 128-byte buffer and prints it, unless
 * the debug-off word at 0x0078FF80 is 2. */
void func_00541760(const char *fmt, ...)
{
    char buf[128];
    va_list ap;

    if (M32(0x0078FF80) != 2) {
        va_start(ap, fmt);
        func_005288c8(buf, fmt, ap);
        va_end(ap);
        func_00505e48(buf);
    }
}

/* 0x0055F688: ps2rna voice configuration (nch0, nch1): stores them, the total voice count and the
 * buffer size (0x4100 bytes per voice) at 0x007A93F0.. and arms the configured flag. Negative
 * counts, or more than 32 voices (nch0 * 2 + nch1), report through the ADX printf and change
 * nothing. */
void criConfigureVoiceCounts(int32_t nch0, int32_t nch1)
{
    int32_t total;

    if (nch0 < 0) {
        func_00541760((const char *)P4_G2H(0x007C6298u), nch0);
        return;
    }
    if (nch1 < 0) {
        func_00541760((const char *)P4_G2H(0x007C62C8u));
        return;
    }
    total = nch0 * 2 + nch1;
    if (total > 32) {
        func_00541760((const char *)P4_G2H(0x007C62F8u), 32);
        return;
    }
    M32(0x007A9418) = nch0;
    M32(0x007A941C) = nch1;
    M32(0x007A93F4) = total * 0x4100;
    M32(0x007A93F8) = 1;
    M32(0x007A93F0) = total;
}


/* ---- AIX player / AIX library --------------------------------------------------------------- */

extern void func_00553b70(void *h);                                  /* aixp handle server */
extern void func_00554fd0(void *h);
extern int32_t func_00555120(void *h);
extern void func_00555470(void *h);
extern void func_00552bd0(void *h);                                  /* aixp handle destroy */
extern void func_005548d0(void);
extern void func_00554720(void);
extern void func_00554778(void);
extern uint32_t func_00552680(void);                                 /* AIX player main-type callback */
extern void func_005546f0(void);                                     /* AIX lock */
extern void func_00554708(void);                                     /* AIX unlock */

/* 0x005555A0: one AIX handle server step. Used handles (byte 0 == 1) in state 1 or 2 continue in
 * 0x00554FD0 / 0x00555120 / 0x00555470; 0x00555120 is retried once when it answers -1. */
void func_005555a0(int8_t *h)
{
    int32_t state;
    int32_t v;

    if (h[0] != 1) {
        return;
    }
    state = h[1];
    if (state == 1) {
        func_00554fd0(h);
        return;
    }
    if (state != 2 || h[3] != 0) {
        return;
    }
    v = *(volatile int32_t *)((uint8_t *)h + 6488);
    if (v == 0) {
        if (func_00555120(h) == -1) {
            func_00555120(h);
        }
        return;
    }
    if (v == 1) {
        func_00555470(h);
    }
}

/* 0x00555570: locked handle step. */
void p3dup_func_00555570(void *h)
{
    func_005546f0();
    func_005555a0(h);
    func_00554708();
}

/* 0x00555658: server step over every AIX handle (0x195c bytes each from 0x0079A330 up to
 * 0x007A08A0). */
void func_00555658(void)
{
    uint8_t *h = (uint8_t *)P4_G2H(0x0079A330);

    do {
        uint8_t *next = h + 0x195c;

        func_00555570(h);
        h = next;
    } while (h < (uint8_t *)P4_G2H(0x007A08A0));
}

/* 0x004dfc38: server step over the four AIX player handles (0x26c bytes each from 0x00799978):
 * used ones (byte 0 == 1) go to 0x00553B70. */
void p4only_func_004dfc38(void)
{
    uint8_t *h = (uint8_t *)P4_G2H(0x00799978);
    int32_t i;

    for (i = 3; i >= 0; i--) {
        if (h[0] == 1) {
            func_00553b70(h);
        }
        h += 0x26c;
    }
}

/* 0x00552658: SVM vsync-type callback of the AIX player: the player step, then the library step. */
uint32_t p3dup_func_00552658(void)
{
    p4only_func_004dfc38();
    func_00555658();
    return 0;
}

/* 0x00554720 AIX library init (counted at 0x0079A328): the first one clears the 0x6570-byte handle
 * area at 0x0079A330. 0x00554778 is the matching finish: it clears the area again at count 0. */
void func_00554720(void)
{
    func_005546f0();
    if (M32(0x0079A328) == 0) {
        func_00521408((void *)P4_G2H(0x0079A330), 0, 0x6570);
    }
    M32(0x0079A328) = M32(0x0079A328) + 1;
    func_00554708();
}

/* 0x005526B0 AIX player init (counted at 0x00799964): the first one starts the ADX library and the
 * AIX library, clears the four player handles (0x9b0 bytes at 0x00799978) and registers the
 * player's SVM callbacks (vsync-type id 0, main type; the main id is kept at 0x00799968). */
void func_005526b0(void)
{
    if (M32(0x00799964) == 0) {
        func_0053ea90();
        func_00554720();
        func_00521408((void *)P4_G2H(0x00799978), 0, 0x9b0);
        func_00564fe8(2, 0, p4_fn_h2g_sig((const void *)func_00552658, "i"), 0, 0x007C31D8u);
        M32(0x00799968) = func_00564dd0(5, p4_fn_h2g_sig((const void *)func_00552680, "i"), 0, 0x007C31E8u);
    }
    M32(0x00799964) = M32(0x00799964) + 1;
}

/* 0x00552760: the matching finish: the last one destroys the used handles, clears the table,
 * removes the SVM callbacks and finishes the AIX and ADX libraries. */
void func_00552760(void)
{
    uint8_t *h = (uint8_t *)P4_G2H(0x00799978);
    int32_t i;

    M32(0x00799964) = M32(0x00799964) - 1;
    if (M32(0x00799964) != 0) {
        return;
    }
    for (i = 3; i >= 0; i--) {
        if (h[0] == 1) {
            func_00552bd0(h);
        }
        h += 0x26c;
    }
    func_00521408((void *)P4_G2H(0x00799978), 0, 0x9b0);
    func_00564ef8(2, 0);
    func_00564ef8(5, M32(0x00799968));
    func_00554778();
    func_0053ec20();
}

/* 0x00559D78: dvCiGetInterface. Resets the dvCi root directory (func_0055b610 with no path) and
 * returns the dvCi CVFS function table at 0x007A1D88. */
void *func_00559d78(void)
{
    func_0055b610(0);
    return (void *)P4_G2H(0x007A1D88);
}

/* 0x0055E1C0: mfCiGetInterface, the mfCi CVFS function table at 0x007A79B0 (Persona 4: 0x00738d00). */
void *func_0055e1c0(void)
{
    return (void *)P4_G2H(0x007A79B0);
}

/* 0x004e5b10: one dvCi object's server step (0x48-byte object: +0 in use, +2 state, +0xc offset, +0x10
 * size, +0x14 read-so-far, +0x1c the pending request). Under the SVM lock, with a pending request the
 * request's status (func_00557d20) decides: 0 (idle, request dropped) and 3 (done: the offset
 * advances by the size and the state becomes 1, the read-so-far taking the size) and 9 (error: state 3)
 * release the request (func_00557ae0) and clear it; the other values 1, 2, 4..8 leave it pending. */
void func_00559e80(uint8_t *obj)
{
    int32_t req = W32(obj, 0x1c);

    if (req == 0) {
        return;
    }
    func_005649a8();
    switch ((uint32_t)func_00557d20(W32(obj, 0x1c))) {
    case 0:
        obj[2] = 0;
        break;
    case 3:
        W32(obj, 0x14) = W32(obj, 0x10);
        obj[2] = 1;
        W32(obj, 0xc) = W32(obj, 0xc) + W32(obj, 0x10);
        break;
    case 9:
        obj[2] = 3;
        break;
    default:
        func_00564a20();
        return;
    }
    func_00557ae0(W32(obj, 0x1c));
    W32(obj, 0x1c) = 0;
    func_00564a20();
}

/* 0x00559F48: the dvCi server: re-entry is refused by a test-and-set flag (0x007A1D80); each of the 40
 * dvCi objects at 0x00733140 that is in use gets its step. */
void func_00559f48(void)
{
    int32_t i;

    if (func_005655e8((int32_t *)P4_G2H(0x007A1D80)) == 0) {
        return;
    }
    for (i = 0; i < 40; i++) {
        uint8_t *obj = (uint8_t *)P4_G2H(0x007A1DF0 + i * 0x48);

        if ((int8_t)obj[0] == 1) {
            {   /* P4PC_DVCI_LOG=a-b: the in-use dvCi objects of the flips a..b (index, state, pending request), to compare two builds' disc request lifetimes */
                static int lo = -2, hi;
                if (lo == -2) { const char *e = getenv("P4PC_DVCI_LOG"); lo = -1; if (e != NULL) { lo = atoi(e); hi = strchr(e, '-') ? atoi(strchr(e, '-') + 1) : lo; } }
                if (lo >= 0 && p4pc_flip_count() >= (uint32_t)lo && p4pc_flip_count() <= (uint32_t)hi)
                    fprintf(stderr, "p4pc: dvci flip %u obj %d state %d req 0x%x off 0x%x size 0x%x done 0x%x\n", (unsigned)p4pc_flip_count(), (int)i, (int)obj[2], (unsigned)W32(obj, 0x1c), (unsigned)W32(obj, 0xc), (unsigned)W32(obj, 0x10), (unsigned)W32(obj, 0x14));
            }
            func_00559e80(obj);
        }
    }
    M32(0x007A1D80) = 0;
}

/* 0x0055E320: the mfCi server: every in-use object of the 40 at 0x007A7A18 (0x38 bytes each) gets
 * func_0055e318. */
void func_0055e320(void)
{
    int32_t i;

    for (i = 0; i < 40; i++) {
        uint8_t *obj = (uint8_t *)P4_G2H(0x007A7A18 + i * 0x38);

        if ((int8_t)obj[0] != 0) {
            func_0055e318(obj);
        }
    }
}
