/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI "dvCi" CD file device (libadxe dvci.c) and its sceIo glue, translated from the retail asm 0x00557D80..0x0055B5C8.
 *
 * The retail functions below have no `// FUN_` marker in the decomp tree (they are either unmarked or sit next to marked statics), so they are
 * port-owned here. Every function follows the retail asm call for call (the callees are the retail ones: func_00558988 trace, func_00558a70 /
 * func_00558aa8 lock pair, func_00505e48 scePrintf, the sceCd wrappers of libadxe at 0x00557A58..0x00558500 ...).
 *
 * Handle (DVS_CI_OBJ, 0x48 bytes, 40 in the table at 0x00733140): +0 used, +1 cached name, +2 state (0 idle, 1 done, 2 reading, 9 sceIo error), +4 size,
 * +8 length in sectors, +0xC position, +0x10 sectors of the running read, +0x14 sectors transferred, +0x18 buffer, +0x1C sceCd request handle,
 * +0x20..+0x43 the file record (+0x24 size), +0x44..+0x46 sceCd mode bytes. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#include "p4pc/ps2_libc.h"
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
void dvCiClose(uint8_t *h);
void func_00559da8(void *a0, const char *a1);

#define P4_GW(a) (*(volatile uint32_t *)P4_G2H(a))
#define P4_STR(a) ((const char *)P4_G2H(a))

extern int func_00505e48(const char *fmt, ...);
extern void func_00558988(int32_t code);
extern void func_00559fd8(char *name);
extern int32_t func_0050fc38(void *rec, const void *name, int32_t mode);
extern int32_t func_0055b120(const char *name);
extern int32_t func_0055b160(const char *name, uint32_t *sector, uint32_t *sectors);
extern void func_0055b030(uint32_t *rec, const char *name, uint8_t *base, int32_t count);
extern void func_005649a8(void);
extern void func_00564a20(void);
extern void func_00557a28(void);
extern void func_00557d58(uint8_t *req);
extern int32_t func_0055a800(const char *name);
extern void func_005416e8(const char *fmt, ...);
extern int32_t func_0055aae8(const char *name, const char *entry);
extern int32_t func_0055aa90(int32_t a, int32_t b);
extern int32_t func_0055aa58(int32_t c);
extern void func_00558a70(void);
extern void func_00558aa8(void);
extern void func_00557d28(void);
extern int32_t func_00558c20(int32_t fd, int32_t cmd, void *arg);
extern int32_t func_005091e8(int32_t fd, int32_t cmd, void *arg);
extern int64_t func_0050acd8(int32_t fd, int64_t off, int32_t whence);
extern int32_t func_00508a78(int32_t fd, int32_t off, int32_t whence);
extern int32_t func_00510ef0(void);
extern int32_t func_00510d60(int32_t a);
extern int32_t func_005655e8(void *p);
extern void func_005649d8(void);
extern void func_00564a50(void);
extern void func_00564978(void);
extern void func_00564990(void);
extern int32_t func_00507230(uint32_t client, uint32_t fno, uint32_t mode, uint32_t send, uint32_t ssize, uint32_t recv, uint32_t rsize,
                             uint32_t endfunc, uint32_t efarg);
extern void func_0055b610(const char *path);
extern void func_00559e80(uint8_t *h);
extern int32_t func_0055b220(const char *name, void *rec);
extern void func_0055a9b0(const char *name, char *out);
extern int32_t func_00510148(int32_t a);
extern int32_t func_00559dd8(void *rec, void *name);
extern void func_00541760(const char *fmt, ...);
extern void func_00559da8(void *obj, const char *msg);
extern uint8_t *func_0055a198(void);
extern void func_0055a1d0(uint8_t *h);
extern uint32_t func_00557a58(void);
extern void func_00503a58(uint32_t a, uint32_t b);
extern int32_t func_00557b80(uint32_t h, uint32_t sector, uint32_t n, uint32_t buf, const uint8_t *mode);
extern void func_00557ae0(uint32_t h);
extern void func_00558610(void);
extern void func_00558500(void);
extern void func_00557e50(uint32_t h);
extern void func_00557f80(uint32_t h);
extern int32_t func_0055c338(uint8_t *h);
extern void func_00559f48(void);
extern void func_0055a638(uint8_t *h);
extern int32_t func_0055a898(uint8_t *h);
extern int32_t func_0055a8a8(uint8_t *h);
extern int32_t func_0055a8c8(uint8_t *h);
extern int32_t p4only_func_004e6560(uint8_t *h);

/* 0x00557D80: polls the descriptor fd = h[0x30] with func_00558c20(fd, 1, &state) while the state word stays 1; a negative result stores it at +0x34 and marks the handle as
 * failed (+2 = 9); more than 0x9000 rounds reports the timeout text at 0x007C46A0. */
void func_00557d80(uint8_t *h)
{
    int32_t state = 1;
    int32_t n = 0;
    int32_t r;

    while (state == 1) {
        func_00558988(0x1100);
        r = func_00558c20(*(int32_t *)(h + 0x30), 1, &state);
        func_00558988(0x1101);
        if (r < 0) {
            *(int32_t *)(h + 0x34) = r;
            *(int8_t *)(h + 2) = 9;
            return;
        }
        func_00557d28();
        n++;
        if (0x9000 < n) {
            func_00505e48(P4_STR(0x007C46A0));
            return;
        }
    }
}

/* 0x00557FE8: when the sceIo layer is up (0x007A08FC) and the handle is in the failed state 2, fetches the pending error (func_00510ef0, with the flag at 0x007A08F8
 * set the bracket func_005649d8 / func_00564a50 is used) while 0x007A0904 is raised; an error that is not 0, -1 and not 0x20 is stored at +0x34, printed (0x0075AB18) and
 * returns 1, else 0. */
int32_t func_00557fe8(uint8_t *h)
{
    int32_t r;
    int32_t v;

    if (P4_GW(0x007A08FC) == 0) {
        return 0;
    }
    if (*(int8_t *)(h + 2) != 2) {
        return 0;
    }
    P4_GW(0x007A0904) = 1;
    if (P4_GW(0x007A08F8) == 1) {
        func_005649d8();
        func_00558988(0x1400);
        r = func_00510ef0();
        func_00558988(0x1401);
        func_00564a50();
        v = r + 1;
    } else {
        func_00558988(0x1500);
        r = func_00510ef0();
        func_00558988(0x1501);
        v = r + 1;
    }
    P4_GW(0x007A0904) = 0;
    if ((uint32_t)v < 2) {
        return 0;
    }
    if (r == 0x20) {
        return 0;
    }
    *(int32_t *)(h + 0x34) = r;
    func_00505e48(P4_STR(0x007C46F8), r);
    return 1;
}

/* 0x004e4698: stores the sign extended low byte of a0 at 0x007A08F4 and 0x007A0924; a0 == 1 prints 0x0075ACE8. Returns the stored value. */
int32_t func_00558a08(int32_t a0)
{
    P4_GW(0x007A08F4) = (uint32_t)(int32_t)(int8_t)a0;
    P4_GW(0x007A0924) = P4_GW(0x007A08F4);
    if (a0 == 1) {
        return func_00505e48(P4_STR(0x007C48C8));
    }
    return (int32_t)P4_GW(0x007A08F4);
}

/* 0x00558AE0: when func_005655e8(0x007A08EC) succeeds, runs func_00510d60(a0) between the trace marks 0x9600 / 0x9601; its non zero result is dropped, a zero one
 * gives func_00510ef0(); the word at 0x007A08EC is cleared; returns that value (0 otherwise). */
int32_t func_00558ae0(int32_t a0)
{
    uint32_t *g = (uint32_t *)P4_G2H(0x007A08EC);
    int32_t r;
    int32_t v = 0;

    if (func_005655e8(g) == 0) {
        return 0;
    }
    func_00558988(0x9600);
    r = func_00510d60(a0);
    func_00558988(0x9601);
    if (r != 0) {
        *g = 0;
        return v;
    }
    v = func_00510ef0();
    *g = 0;
    return v;
}

/* 0x00558B68: sceIo seek under the func_00558a70 / func_00558aa8 lock; with 0x007A0920 == 1 func_0050acd8 (text 0x007C48E0 on failure), else func_00508a78 (0x007C4900).
 * The 64-bit backend preserves the offset and result; the legacy backend sign-extends its low word. */
int64_t func_00558b68(int32_t a0, int64_t a1, int32_t a2)
{
    int64_t r;

    func_00558a70();
    if (P4_GW(0x007A0920) == 1) {
        r = func_0050acd8(a0, a1, a2);
        if (r < 0) {
            func_00505e48(P4_STR(0x007C48E0), r);
        }
    } else {
        r = func_00508a78(a0, (int32_t)a1, a2);
        if (r < 0) {
            func_00505e48(P4_STR(0x007C4900), r);
        }
    }
    func_00558aa8();
    return r;
}

/* 0x00558C20: func_005091e8(a0, a1, a2) under the lock; a negative result prints 0x007C4920. */
int32_t func_00558c20(int32_t a0, int32_t a1, void *a2)
{
    int32_t r;

    func_00558a70();
    r = func_005091e8(a0, a1, a2);
    if (r < 0) {
        func_00505e48(P4_STR(0x007C4920), r);
    }
    func_00558aa8();
    return r;
}

extern int32_t sceRead(int32_t fd, void *buf, int32_t n);

/* 0x00558D58: sceRead(a0, a1, a2) under the lock; a negative result prints 0x007C4980. */
int32_t func_00558d58(int32_t a0, void *a1, int32_t a2)
{
    int32_t r;

    func_00558a70();
    r = sceRead(a0, a1, a2);
    if (r < 0) {
        func_00505e48(P4_STR(0x007C4980), r);
    }
    func_00558aa8();
    return r;
}

/* 0x00559C10: one call into the sif rpc client at 0x007A19E0: the n1 words at a1 are copied to 0x009979C0, func_00507230(client, a0 + 0x400, 0, 0x009979C0, 4 * n1,
 * 0x00997AC0, 4 * n2, 0, 0) runs between func_00564978 / func_00564990, and the n2 reply words at 0x00997AC0 are copied to a3. Returns the first reply word. */
int32_t func_00559c10(uint32_t a0, uint32_t *a1, int32_t n1, uint32_t *a3, int32_t n2)
{
    uint32_t *snd = (uint32_t *)P4_G2H(0x009979C0);
    uint32_t *rcv = (uint32_t *)P4_G2H(0x00997AC0);
    int32_t i;

    func_00564978();
    if (n1 > 0) {
        for (i = 0; i < n1; i++) {
            snd[i] = a1[i];
        }
    }
    func_00507230(0x007A19E0, a0 + 0x400, 0, 0x009979C0, (uint32_t)n1 << 2, 0x00997AC0, (uint32_t)n2 << 2, 0, 0);
    if (n2 > 0) {
        for (i = 0; i < n2; i++) {
            a3[i] = rcv[i];
        }
    }
    func_00564990();
    return (int32_t)rcv[0];
}

/* 0x0055A050: 1 when the name a0 can be resolved: func_0055b220(name, &rec) with rec[1] != 0 gives 1; else func_0055a9b0(name, 0x007A2930) and the sceCd search
 * func_00559dd8(&rec, 0x007A2930) (between the trace marks 0x8100 / 0x8101, func_00510148(0) syncs) decide. Null gives 0. */
int32_t func_0055a050(const char *a0)
{
    uint32_t rec[9] = {0};

    if (a0 == 0) {
        return 0;
    }
    func_0055b220(a0, rec);
    if (rec[1] != 0) {
        return 1;
    }
    func_0055a9b0(a0, (void *)P4_G2H(0x007A2930));
    func_00558988(0x8100);
    func_00510148(0);
    func_00558988(0x8101);
    if (func_00559dd8(rec, (void *)P4_G2H(0x007A2930)) == 0) {
        return 0;
    }
    return 1;
}

/* 0x0055A0D8 (dvCiGetFileSize): resolves the name like func_0055a050; a null name prints 0x0075B068, a resolved record returns rec[1], a failed sceCd search prints the name
 * (0x0075B098) and 0x0075B0C0 through func_00559da8(0, text). */
int32_t dvCiGetFileSize(const char *a0)
{
    uint32_t rec[9] = {0};
    const char *msg;

    if (a0 == 0) {
        msg = P4_STR(0x007C4C48);
    } else {
        func_0055b220(a0, rec);
        if (rec[1] != 0) {
            return (int32_t)rec[1];
        }
        func_0055a9b0(a0, (void *)P4_G2H(0x007A2930));
        func_00558988(0x8200);
        func_00510148(0);
        func_00558988(0x8201);
        if (func_00559dd8(rec, (void *)P4_G2H(0x007A2930)) != 0) {
            return (int32_t)rec[1];
        }
        func_00541760(P4_STR(0x007C4C78), (void *)P4_G2H(0x007A2930));
        msg = P4_STR(0x007C4CA0);
    }
    func_00559da8(0, msg);
    return 0;
}

/* 0x004e5e80 (dvCiOpen): a null name, a non zero rw (a2) or an exhausted table (func_0055a198) print their text (0x0075B0F0 / B118 / B140) and give 0. The record at +0x20 is
 * filled by func_0055b220(name, h + 0x20); when its size (+0x24) is 0 the name is searched on the disc (func_0055a9b0 / func_00559dd8 with the trace marks 0x8300 / 0x8301; a failure
 * prints 0x0075B198, frees the handle with func_0055a1d0 and gives 0), else byte +1 says it came from the cache. The handle gets +8 = (size + 0x7FF) >> 11, +0 = 1, +4 = size,
 * the counters cleared, +0x1C cleared, and +8 = 0x7FFFFFFF when func_0055b220 returned 1. Returns the handle. */
uint8_t *dvCiOpen(const char *a0, void *a1, int32_t a2)
{
    uint8_t *h;
    int32_t r;
    uint32_t size;
    const char *msg;

    if (a0 == 0) {
        msg = P4_STR(0x007C4CD0);
    } else if (a2 != 0) {
        msg = P4_STR(0x007C4CF8);
    } else {
        h = func_0055a198();
        if (h != 0) {
            r = func_0055b220(a0, h + 0x20);
            if (*(uint32_t *)(h + 0x24) == 0) {
                func_0055a9b0(a0, (void *)P4_G2H(0x007A2930));
                func_00541760(P4_STR(0x007C4D50), (void *)P4_G2H(0x007A2930));
                func_00558988(0x8300);
                func_00510148(0);
                func_00558988(0x8301);
                if (func_00559dd8(h + 0x20, (void *)P4_G2H(0x007A2930)) == 0) {
                    func_00559da8(0, P4_STR(0x007C4D78));
                    func_0055a1d0(h);
                    return 0;
                }
                h[1] = 0;
            } else {
                h[1] = 1;
            }
            size = *(uint32_t *)(h + 0x24);
            *(uint32_t *)(h + 8) = (size + 0x7FF) >> 11;
            h[0] = 1;
            *(uint32_t *)(h + 4) = size;
            *(uint32_t *)(h + 0xC) = 0;
            *(uint32_t *)(h + 0x18) = 0;
            *(uint32_t *)(h + 0x10) = 0;
            *(uint32_t *)(h + 0x14) = 0;
            h[2] = 0;
            *(uint32_t *)(h + 0x1C) = 0;
            if (r == 1) {
                *(uint32_t *)(h + 8) = 0x7FFFFFFF;
            }
            return h;
        }
        msg = P4_STR(0x007C4D20);
    }
    func_00559da8(0, msg);
    return 0;
}

/* 0x0055A368 (dvCiClose): a null handle does nothing; a handle in state >= 2 is stopped first (func_0055a638); the used byte is cleared and the handle freed (func_0055a1d0). */
void p3dup_dvCiClose(uint8_t *h)
{
    if (h == 0) {
        return;
    }
    if (h[2] < 2) {
        h[0] = 0;
    } else {
        func_0055a638(h);
        h[0] = 0;
    }
    func_0055a1d0(h);
}

/* 0x0055A3C0 (dvCiSeek): mode 0 sets the position (+0xC) to a1, mode 1 adds it, mode 2 sets it to the length (+8) plus a1; the position is clamped to [0, length], +0x14 cleared,
 * and returned. A null handle prints 0x007C4DA8. */
int32_t func_0055a3c0(uint8_t *h, int32_t a1, int32_t mode)
{
    int32_t len;
    int32_t pos;

    if (h == 0) {
        func_00559da8(0, P4_STR(0x007C4DA8));
        return 0;
    }
    len = *(int32_t *)(h + 8);
    if (mode == 0) {
        *(int32_t *)(h + 0xC) = a1;
    } else if (mode == 2) {
        *(int32_t *)(h + 0xC) = len + a1;
    } else if (mode == 1) {
        *(int32_t *)(h + 0xC) = *(int32_t *)(h + 0xC) + a1;
    }
    pos = *(int32_t *)(h + 0xC);
    *(int32_t *)(h + 0x14) = 0;
    if (!(pos < len)) {
        pos = len;
    }
    if (pos < 0) {
        pos = 0;
    }
    *(int32_t *)(h + 0xC) = pos;
    return pos;
}

/* 0x0055A458 (dvCiTell): the position (+0xC); a null handle prints 0x007C4DA8 and gives 0. */
int32_t func_0055a458(uint8_t *h)
{
    if (h == 0) {
        func_00559da8(0, P4_STR(0x007C4DA8));
        return 0;
    }
    return *(int32_t *)(h + 0xC);
}

/* 0x004e6120 (dvCiReqRd): starts reading a1 sectors into a2. A null handle, a negative count or a null buffer print (0x007C4DA8 / B1E0 / B200) and give 0; a handle in state 2
 * gives 0; a count of 0 marks the handle done (+2 = 1). Otherwise a sceCd request (func_00557a58) is made: the sector count is limited to what is left (+8 - +0xC), the mode bytes
 * at 0x007A2A70 are copied to +0x44..+0x46, func_00503a58 gets the buffer range, func_00557b80(request, +0x20 + +0xC, count, buffer, mode) starts it (a failure releases the request and
 * gives 0). Normally the state becomes 2 and the count is returned; when 0x007A2A74 is 1 the read is waited for (func_00510148(0), func_00558610, func_00558500, func_00557e50 and
 * func_00557ae0 of the request), +0x14 = a1, the position advances by the count and the state becomes 1. */
int32_t dvCiReqRd(uint8_t *h, int32_t a1, uint32_t a2)
{
    uint32_t req;
    int32_t remain;
    int32_t n;
    int32_t flag;
    const char *msg;

    if (h == 0) {
        msg = P4_STR(0x007C4DA8);
    } else if (a1 < 0) {
        msg = P4_STR(0x007C4DC0);
    } else if (a2 == 0) {
        msg = P4_STR(0x007C4DE0);
    } else {
        if ((int8_t)h[2] == 2) {
            return 0;
        }
        if (a1 == 0) {
            h[2] = 1;
            return 0;
        }
        req = func_00557a58();
        *(uint32_t *)(h + 0x1C) = req;
        if (req == 0) {
            return 0;
        }
        remain = *(int32_t *)(h + 8) - *(int32_t *)(h + 0xC);
        n = a1;
        if (!(a1 < remain)) {
            n = remain;
        }
        h[0x44] = *(uint8_t *)P4_G2H(0x007A2A70);
        h[0x45] = *(uint8_t *)P4_G2H(0x007A2A71);
        h[0x46] = *(uint8_t *)P4_G2H(0x007A2A72);
        *(int32_t *)(h + 0x10) = n;
        *(uint32_t *)(h + 0x18) = a2;
        func_00503a58(a2, a2 + ((uint32_t)n << 11) - 1);
        if (func_00557b80(*(uint32_t *)(h + 0x1C), *(uint32_t *)(h + 0x20) + *(uint32_t *)(h + 0xC), *(uint32_t *)(h + 0x10), *(uint32_t *)(h + 0x18), h + 0x44) == 0) {
            func_00557ae0(*(uint32_t *)(h + 0x1C));
            return 0;
        }
        flag = (int32_t)P4_GW(0x007A2A74);
        if (flag != 1) {
            h[2] = 2;
            return *(int32_t *)(h + 0x10);
        }
        func_00510148(0);
        func_00558610();
        func_00558500();
        func_00557e50(*(uint32_t *)(h + 0x1C));
        func_00557ae0(*(uint32_t *)(h + 0x1C));
        *(uint32_t *)(h + 0x1C) = 0;
        *(int32_t *)(h + 0x14) = a1;
        *(int32_t *)(h + 0xC) = *(int32_t *)(h + 0xC) + *(int32_t *)(h + 0x10);
        h[2] = 1;
        return *(int32_t *)(h + 0x10);
    }
    func_00559da8(h, msg);
    return 0;
}

/* 0x0055A638 (dvCiStopTr): stops a running transfer: a null handle prints 0x007C4DA8; a handle below state 2 is left alone; else the request (+0x1C) is aborted (func_00557f80),
 * and func_00558500, func_00559f48 and func_0055c338(handle) are repeated until the state leaves 2 (more than 0x9FFFF rounds print 0x007C4E08). +0x14 and the state are cleared. */
void func_0055a638(uint8_t *h)
{
    int32_t n = 0;

    if (h == 0) {
        func_00559da8(0, P4_STR(0x007C4DA8));
        return;
    }
    if (h[2] < 2) {
        return;
    }
    if (*(uint32_t *)(h + 0x1C) != 0) {
        func_00557f80(*(uint32_t *)(h + 0x1C));
    }
    for (;;) {
        func_00558500();
        func_00559f48();
        func_0055c338(h);
        if ((int8_t)h[2] != 2) {
            *(uint32_t *)(h + 0x14) = 0;
            break;
        }
        n++;
        if (0x9FFFF < n) {
            func_00541760(P4_STR(0x007C4E08));
            *(uint32_t *)(h + 0x14) = 0;
            break;
        }
    }
    h[2] = 0;
}

/* 0x0055C338 (dvCiGetStat): the sign extended state byte; a null handle prints 0x007C4DA8 and gives 0. */
int32_t func_0055c338(uint8_t *h)
{
    if (h == 0) {
        func_00559da8(0, P4_STR(0x007C4DA8));
        return 0;
    }
    return (int8_t)h[2];
}

/* 0x0055A760 (dvCiGetNumTr): the number of bytes transferred (+0x14 sectors of 2048) in state 1, else 0; a null handle prints 0x007C4DA8. */
int32_t func_0055a760(uint8_t *h)
{
    if (h == 0) {
        func_00559da8(0, P4_STR(0x007C4DA8));
        return 0;
    }
    if ((int8_t)h[2] != 1) {
        return 0;
    }
    return (int32_t)(*(uint32_t *)(h + 0x14) << 11);
}

/* 0x004e6480: the word at 0x007A1D7C. */
int32_t func_0055a7f0(void)
{
    return (int32_t)P4_GW(0x007A1D7C);
}

/* 0x004e6578: maps the sceCd error code a1 (when a0 is non null): 0xC8 func_0055a898(), 0xC9 func_0055a8a8(), 0xCA and 0xCC func_0055a8c8(), 0xCB and 0xCD p4only_func_004e6560(),
 * 0x12B 1; other codes and a null a0 give 0. */
int32_t p4only_func_004e6578(void *a0, int32_t a1)
{
    if (a0 == 0) {
        return 0;
    }
    switch (a1) {
    case 0xC8:
        return func_0055a898((uint8_t *)a0);
    case 0xC9:
        return func_0055a8a8((uint8_t *)a0);
    case 0xCA:
    case 0xCC:
        return func_0055a8c8((uint8_t *)a0);
    case 0xCB:
    case 0xCD:
        return p4only_func_004e6560((uint8_t *)a0);
    case 0x12B:
        return 1;
    }
    return 0;
}

/* 0x0055B5C8: 1 when the name a0's record (func_0055b220(name, &rec)) has a non zero first word, else 0. */
int32_t func_0055b5c8(const char *a0)
{
    uint32_t rec[12] = {0};

    func_0055b220(a0, rec);
    return rec[0] != 0;
}

/* ---- the sceCd request slot and libadxe dvCi helpers (0x00557A58..0x0055B220) ---------------------------------------------------------------
 * The single request slot lives at 0x007A08B0: +0 used, +1 kind (1 sceCd read, 2 sceIo), +2 status (0 idle, 1 started, 2 running, 3 done, 9 error), +3 = -1,
 * +4 abort flag, +8 / +0xC / +0x10 the sceCd read arguments (+0x14 its mode bytes) or +0x18 descriptor, +0x20 / +0x28 the 64 bit byte count / position of a
 * sceIo read, +0x30 the descriptor. The counters at 0x007A0910 / 0x007A0914 count the slot allocations / releases and 0x007A090C the completed requests. */
extern void func_00557d80(uint8_t *req);
extern void *func_00521408(void *d, int32_t c, uint32_t n);
extern int32_t func_00508670(const char *name, int32_t flags, int32_t mode);
extern int32_t func_00508900(int32_t fd);

/* 0x00557D28: the busy wait of the request poll (about 512 rounds of nops). */
void func_00557d28(void)
{
    volatile int32_t v = 0x3FFF;

    v = v - 0x20;
    while (v >= 0) {
        v = v - 0x20;
    }
}

/* 0x00557A58: takes the request slot when it is free: clears it (func_00557a28), marks it used, counts the allocation (0x007A0910), status 0, byte +3 = -1 and +4 = 0;
 * returns the slot or 0. */
uint32_t func_00557a58(void)
{
    uint8_t *req = (uint8_t *)P4_G2H(0x007A08B0);
    uint32_t r = 0;

    func_005649a8();
    if (*(int8_t *)req == 0) {
        func_00557a28();
        req[0] = 1;
        r = P4_H2G(req);
        req[3] = (uint8_t)-1;
        req[2] = 0;
        P4_GW(0x007A0910) = P4_GW(0x007A0910) + 1;
        *(uint32_t *)(req + 4) = 0;
    }
    func_00564a20();
    return r;
}

/* 0x00557AE0: releases the request slot a0: another pointer prints 0x007C4640 (func_00505e48(text, a0, slot)); a slot whose status is not 0, 3 or 9 prints 0x007C4680; then the
 * slot is cleared (func_00557a28), unused and the release counted (0x007A0914). */
void func_00557ae0(uint32_t h)
{
    uint8_t *a0 = (uint8_t *)P4_G2H(h);
    uint8_t *req = (uint8_t *)P4_G2H(0x007A08B0);
    int32_t st;

    func_005649a8();
    if (a0 != req) {
        func_00505e48(P4_STR(0x007C4640), a0, req);
    } else {
        st = (int8_t)a0[2];
        if (st != 0 && st != 3 && st != 9) {
            func_00505e48(P4_STR(0x007C4680));
        }
        func_00557a28();
        req[0] = 0;
        P4_GW(0x007A0914) = P4_GW(0x007A0914) + 1;
    }
    func_00564a20();
}

/* 0x00557B80: starts a sceCd read on the idle request a0 (status 0, 3 or 9) unless func_00510148(1) says the drive is busy (trace marks 0x1200 / 0x1201): status 1, kind 1,
 * +8 = a1, +0xC = a2, +0x10 = a3, the 4 mode bytes at a4 copied to +0x14, +4 = 0; returns 1 when it was started, else 0. */
int32_t func_00557b80(uint32_t h, uint32_t a1, uint32_t a2, uint32_t a3, const uint8_t *a4)
{
    uint8_t *a0 = (uint8_t *)P4_G2H(h);
    int32_t r16;
    int32_t r = 0;
    int32_t st;

    func_00558988(0x1200);
    r16 = func_00510148(1);
    func_00558988(0x1201);
    if (r16 == 1) {
        return 0;
    }
    func_005649a8();
    st = (int8_t)a0[2];
    if (st == 0 || st == 3 || st == 9) {
        a0[2] = 1;
        r = 1;
        a0[1] = 1;
        *(uint32_t *)(a0 + 8) = a1;
        memcpy(a0 + 0x14, a4, 4);
        *(uint32_t *)(a0 + 0xC) = a2;
        *(uint32_t *)(a0 + 0x10) = a3;
        *(uint32_t *)(a0 + 4) = 0;
    }
    func_00564a20();
    return r;
}

/* 0x00557C70: starts a sceIo read on the idle request a0: +0x30 = fd (a1), kind 2, status 1, +0x18 = a4 (buffer), +0x20 = a3 (64 bit byte count), +0x28 = a2 (64 bit position), +4 = 0; returns 1 when started. */
int32_t func_00557c70(uint32_t h, int32_t a1, int64_t a2, int64_t a3, uint32_t a4)
{
    uint8_t *a0 = (uint8_t *)P4_G2H(h);
    int32_t r = 0;
    int32_t st;

    func_005649a8();
    st = (int8_t)a0[2];
    if (st == 0 || st == 3 || st == 9) {
        *(int32_t *)(a0 + 0x30) = a1;
        a0[1] = 2;
        a0[2] = 1;
        r = 1;
        *(uint32_t *)(a0 + 0x18) = a4;
        *(int64_t *)(a0 + 0x20) = a3;
        *(int64_t *)(a0 + 0x28) = a2;
        *(uint32_t *)(a0 + 4) = 0;
    }
    func_00564a20();
    return r;
}

/* 0x00557E50: waits for the request a0 under the guard word 0x007A08EC (func_00564978 / func_00564990; up to 1000 rounds of func_00557d28 while the guard is taken), then,
 * when the request status is 2, runs its handler by kind (kind 1 func_00557d58(request), kind 2 func_00557d80(request)); a status other than 9 afterwards becomes 3 and
 * the completion counter 0x007A090C is incremented. The guard is released. */
void func_00557e50(uint32_t h)
{
    uint8_t *a0 = (uint8_t *)P4_G2H(h);
    int16_t i = 0;
    int32_t st;
    uint8_t *req = (uint8_t *)P4_G2H(0x007A08B0);

    for (;;) {
        if (!(i < 0x3E8)) {
            st = (int8_t)a0[2];
            break;
        }
        func_00564978();
        if (P4_GW(0x007A08EC) != 1) {
            P4_GW(0x007A08EC) = 1;
            func_00564990();
            st = (int8_t)a0[2];
            break;
        }
        func_00564990();
        func_00557d28();
        i = (int16_t)(i + 1);
    }
    if (st != 2) {
        P4_GW(0x007A08EC) = 0;
        return;
    }
    if ((int8_t)req[1] == 1) {
        func_00557d58(a0);
    }
    if ((int8_t)req[1] == st) {
        func_00557d80(a0);
    }
    if ((int8_t)a0[2] != 9) {
        a0[2] = 3;
        P4_GW(0x007A090C) = P4_GW(0x007A090C) + 1;
    }
    P4_GW(0x007A08EC) = 0;
}

/* 0x00557F80: flags the request a0 for abort (+4 = 1) under the request lock; a null request prints 0x007C46C0 and an already flagged one 0x007C46E0. */
void func_00557f80(uint32_t h)
{
    uint8_t *a0 = (uint8_t *)P4_G2H(h);
    func_005649a8();
    if (a0 == 0) {
        func_00505e48(P4_STR(0x007C46C0));
    } else if (*(int32_t *)(a0 + 4) != 1) {
        *(int32_t *)(a0 + 4) = 1;
    } else {
        func_00505e48(P4_STR(0x007C46E0));
    }
    func_00564a20();
}

/* 0x00558A70: the sceIo lock (func_005649d8) when 0x007A0924 == 1. */
void func_00558a70(void)
{
    if (P4_GW(0x007A0924) == 1) {
        func_005649d8();
    }
}

/* 0x00558AA8: the sceIo unlock (func_00564a50) when 0x007A0924 == 1. */
void func_00558aa8(void)
{
    if (P4_GW(0x007A0924) == 1) {
        func_00564a50();
    }
}

/* 0x00558C98: sceIo open under the lock; a negative descriptor prints 0x007C4940. */
int32_t func_00558c98(const char *a0, int32_t a1)
{
    int32_t r;

    func_00558a70();
    r = func_00508670(a0, a1, 0);
    if (r < 0) {
        func_00505e48(P4_STR(0x007C4940), r);
    }
    func_00558aa8();
    return r;
}

/* 0x00558D00: sceIo close under the lock; a negative result prints 0x007C4960. */
int32_t func_00558d00(int32_t a0)
{
    int32_t r;

    func_00558a70();
    r = func_00508900(a0);
    if (r < 0) {
        func_00505e48(P4_STR(0x007C4960), r);
    }
    func_00558aa8();
    return r;
}

/* 0x00559DA8: calls the error callback at 0x007A1D74 (object 0x007A1D78) as callback(object, a1, a0) when one is set. */
void p3dup_func_00559da8(void *a0, const char *a1)
{
    void (*cb)(void *, const char *, void *) = (void (*)(void *, const char *, void *))p4_fn_g2h_sig(P4_GW(0x007A1D74), P4_SIG(3, 0, 1, 1, 1, 0, 0, 0));

    if (cb != 0) {
        cb((void *)P4_G2H(P4_GW(0x007A1D78)), a1, a0);
    }
}

/* 0x00559DD8: the sceCd file search func_0050fc38(a0, a1, mode at 0x007A1D7C) between the trace marks 0x8000 / 0x8001. */
int32_t func_00559dd8(void *a0, void *a1)
{
    int32_t r;

    func_00558988(0x8000);
    r = func_0050fc38(a0, a1, (int32_t)P4_GW(0x007A1D7C));
    func_00558988(0x8001);
    return r;
}

/* 0x004e5e28: the last free (used byte 0) handle of the dvCi table at 0x00733140 (40 entries of 0x48), or 0. */
uint8_t *func_0055a198(void)
{
    uint8_t *p = (uint8_t *)P4_G2H(0x007A1DF0);
    uint8_t *r = 0;
    int32_t i;

    for (i = 0x27; i >= 0; i--, p += 0x48) {
        if (*(int8_t *)p == 0) {
            r = p;
        }
    }
    return r;
}

/* 0x004e5e60: clears a dvCi handle (0x48 bytes). */
void func_0055a1d0(uint8_t *h)
{
    func_00521408(h, 0, 0x48);
}

/* 0x004e6528: the sector count (+0x14) shifted up by 11 bits as a 64 bit value, high word (sector count >> 21). */
int32_t func_0055a898(uint8_t *h)
{
    return (int32_t)(((int64_t)*(int32_t *)(h + 0x14) << 11) >> 32);
}

/* 0x004e6538: the sector count (+0x14) * 2048, low word. */
int32_t func_0055a8a8(uint8_t *h)
{
    return (int32_t)((uint32_t)*(int32_t *)(h + 0x14) << 11);
}

/* 0x004e6560: func_0055a800(handle). */
int32_t p4only_func_004e6560(uint8_t *h)
{
    return func_0055a800((const char *)h);
}

/* 0x0055A9B0: builds the disc path of the name a0 in a1: the directory prefix at 0x007A2A80, a "/" (0x007C4E30) unless the name starts with one or a backslash,
 * the name, ";1" (0x007C4E38) unless it already ends with it; func_00559fd8 then converts it. */
void func_0055a9b0(const char *a0, char *a1)
{
    size_t n;

    strcpy(a1, (const char *)P4_G2H(0x007A2A80));
    if (a0[0] != '/' && a0[0] != '\\') {
        strcat(a1, P4_STR(0x007C4E30));
    }
    strcat(a1, a0);
    n = strlen(a1);
    if (func_00524128(a1 + n - 2, P4_STR(0x007C4E38)) != 0) {
        strcat(a1, P4_STR(0x007C4E38));
    }
    func_00559fd8(a1);
}

/* 0x0055B220: the file record of the name a0 into rec[0] (sector) and rec[1] (size in bytes). The name equal to the text at 0x007C4F00 gives {0, -1}, prints 0x007C4F08 and returns 1.
 * Otherwise func_0055b120() == 1 gives {sector, sectors << 11} from func_0055b160(name, &sector, &sectors) and 0; else the record is cleared and, when the list
 * word 0x007A2A60 is set, func_0055b030(rec, name, 0x007A2A60 word, 0x007A2A64 word) fills it; 0. */
int32_t func_0055b220(const char *a0, void *rec_)
{
    uint32_t *rec = (uint32_t *)rec_;
    uint32_t sector;
    uint32_t sectors;
    uint32_t head;

    if (func_00524128(P4_STR(0x007C4F00), a0) == 0) {
        rec[1] = (uint32_t)-1;
        rec[0] = 0;
        func_00541760(P4_STR(0x007C4F08));
        return 1;
    }
    if (func_0055b120(a0) == 1) {
        func_0055b160(a0, &sector, &sectors);
        rec[1] = sectors << 11;
        rec[0] = sector;
        return 0;
    }
    rec[0] = 0;
    rec[1] = 0;
    head = P4_GW(0x007A2A60);
    if (head != 0) {
        func_0055b030(rec, a0, (uint8_t *)P4_G2H(head), (int32_t)P4_GW(0x007A2A64));
    }
    return 0;
}

/* 0x00557A28: clears the request slot (0x38 bytes at 0x007A08B0). */
void func_00557a28(void)
{
    func_00521408((void *)P4_G2H(0x007A08B0), 0, 0x38);
}

/* 0x00557D58: the sceCd wait of a read request: func_00510148(0) between the trace marks 0x1300 / 0x1301. */
void func_00557d58(uint8_t *a0)
{
    (void)a0;
    func_00558988(0x1300);
    func_00510148(0);
    func_00558988(0x1301);
}

/* 0x00559FD8: turns the disc path a0 into the sceCd form: '/' becomes a backslash and lower case letters upper case. */
void func_00559fd8(char *a0)
{
    size_t n = strlen(a0);
    size_t i;
    uint32_t u;

    for (i = 0; i < n; i++) {
        u = (uint8_t)a0[i];
        if ((int8_t)a0[i] == '/') {
            a0[i] = '\\';
            u = '\\';
        }
        if (u - 0x61 < 0x1A) {
            a0[i] = (char)(u - 0x20);
        }
    }
}

/* 0x0055A800: the size of the file a0: func_0055b220(name, &rec) with rec[1] != 0 gives rec[1]; else func_0055a9b0(name, 0x007A2930), the sceCd search
 * func_00559dd8(&rec, 0x007A2930) (trace marks 0x8400 / 0x8401, func_00510148(0) first) and rec[1] when it found the file; otherwise 0x0075B098 is printed with the path and 0 returned. */
int32_t func_0055a800(const char *a0)
{
    uint32_t rec[16] = {0};

    func_0055b220(a0, rec);
    if (rec[1] != 0) {
        return (int32_t)rec[1];
    }
    func_0055a9b0(a0, (char *)P4_G2H(0x007A2930));
    func_00558988(0x8400);
    func_00510148(0);
    func_00558988(0x8401);
    if (func_00559dd8(rec, (void *)P4_G2H(0x007A2930)) != 0) {
        return (int32_t)rec[1];
    }
    func_00541760(P4_STR(0x007C4C78), (void *)P4_G2H(0x007A2930));
    return 0;
}

/* 0x0055B030: searches the table at a2 of a3 entries of 8 bytes for the name a1: entry i is compared (func_0055aae8(name, a2 + (word 0x00733DB8 << 3) + i * (word 0x00733DBC + 1)),
 * 0 = equal) and the first equal entry's two words are copied to a0; none clears a0. */
void func_0055b030(uint32_t *a0, const char *a1, uint8_t *a2, int32_t a3)
{
    int32_t i = 0;
    uint8_t *w = a2;
    uint32_t *g = (uint32_t *)P4_G2H(0x007A2A60);

    if (a3 > 0) {
        do {
            uint32_t stride = g[3];
            uint32_t off = g[2];
            uint32_t idx = stride * (uint32_t)i + (uint32_t)i;

            i++;
            if (func_0055aae8(a1, (const char *)(a2 + ((off << 3) + idx))) == 0) {
                a0[0] = *(uint32_t *)w;
                a0[1] = *(uint32_t *)(w + 4);
                return;
            }
            w += 8;
        } while (i < a3);
    }
    a0[1] = 0;
    a0[0] = 0;
}

/* 0x0055B120: 1 when the name a0 has the form of a memory file name: 17 characters with a '.' at position 8. */
int32_t func_0055b120(const char *a0)
{
    if (strlen(a0) != 0x11) {
        return 0;
    }
    return (int8_t)a0[8] == '.';
}

/* 0x0055B160: parses "<sector>.<sectors>" (hex) into *a1 / *a2 (a2 may be null), prints the name, sector and size through func_005416e8 (0x007C4EC0 / B2F8 / B308; the size is read
 * through a2 even when it is null, as the retail code does) and returns 1. */
int32_t func_0055b160(const char *a0, uint32_t *a1, uint32_t *a2)
{
    uint32_t pg = P4_H2G(a0);
    const char *p;

    *a1 = (uint32_t)func_00525e98(a0, &pg, 0x10);
    p = (const char *)P4_G2H(pg);
    if (*p != 0) {
        p = p + 1;
    }
    if (a2 != 0) {
        pg = P4_H2G(p);
        *a2 = (uint32_t)func_00525e98(p, &pg, 0x10);
        p = (const char *)P4_G2H(pg);
    }
    func_005416e8(P4_STR(0x007C4EC0), a0);
    func_005416e8(P4_STR(0x007C4ED8), *a1);
    func_005416e8(P4_STR(0x007C4EE8), *a2);
    return 1;
}

/* 0x0055AAE8: the file name compare of the disc list: -1 when the lengths differ or func_0055aa90 (the character compare, non zero for a difference) finds a differing pair, else 0. */
int32_t func_0055aae8(const char *a0, const char *a1)
{
    int32_t n0 = (int32_t)strlen(a0);
    int32_t n1 = (int32_t)strlen(a1);
    int32_t i;

    if (n0 != n1) {
        return -1;
    }
    if (n0 > 0) {
        i = 0;
        do {
            int32_t c0 = (int8_t)a0[i];
            int32_t c1 = (int8_t)a1[i];

            i++;
            if (func_0055aa90(c0, c1) != 0) {
                return -1;
            }
        } while (i < n0);
    }
    return 0;
}

/* 0x0055AA58: the disc name character form of the (signed byte) c: a backslash becomes '/', lower case letters upper case, anything else is unchanged. */
int32_t func_0055aa58(int32_t c)
{
    int32_t v = (int8_t)c;
    int32_t u = v;

    if ((uint32_t)(v - 0x61) < 0x1A) {
        u = (int8_t)(v - 0x20);
    }
    return (v ^ 0x5C) != 0 ? u : 0x2F;
}

/* 0x0055AA90: -1 when the characters a and b differ in the form of func_0055aa58, else 0. */
int32_t func_0055aa90(int32_t a, int32_t b)
{
    int32_t x = func_0055aa58((int8_t)a);
    int32_t y = func_0055aa58((int8_t)b);

    return (x ^ y) != 0 ? -1 : 0;
}
