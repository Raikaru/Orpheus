/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI ACS (audio control server) glue and the ACS fader, translated from the retail asm and checked
 * against it function by function (0x004bd6a0..0x005353A0 range, boot path: sdkSndInit ->
 * ACSSVR_Init).
 *
 * ACSSVR object (0xb0 bytes, owned by the caller): +0x00 sixteen ACSSND handles, +0x40 pointer to the
 * fader at +0x44 (0x60 bytes), +0x4c voice-highlight flag, +0xa4 init count, +0xa8 init-in-progress,
 * +0xac the SVM main-server slot id.
 * ACSFDR fader (offsets in the object that func_00531d68 initialises): +0 state byte, +4 step,
 * +8 tick, +0xc, +0x10/+0x14 timing words, +0x18 curve byte, +0x1c current dB*10, +0x20 current
 * linear level, +0x24/+0x28 target and previous dB*10.
 *
 * Callees with a retail address are called by their retail names (func_XXXXXXXX); the generator
 * binds each to the native or to the trap stub at that address.
 */
#include "p4pc/ee_dlibm.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
void func_00531a90(uint8_t *f);
uint32_t func_00535170(uint8_t *svr);
void func_00535250(uint8_t *blk);
void func_00535340(uint8_t *blk);

#define W32(p, off) (*(int32_t *)((uint8_t *)(p) + (off)))
#define U32(p, off) (*(uint32_t *)((uint8_t *)(p) + (off)))
#define B8(p, off) (*(int8_t *)((uint8_t *)(p) + (off)))

extern void func_00521408(void *dst, int32_t c, uint32_t n);      /* memset */
extern void func_0053ae08(const char *msg);                        /* ADXERR_CallErrFunc1 */
extern void func_0053ea90(void);                                   /* ADXF init */
extern void func_0053ec20(void);                                   /* ADXF finish */
extern void func_005526b0(void);                                   /* aixp init */
extern void func_00552760(void);                                   /* aixp finish */
extern int32_t func_00564ef8(int32_t svtype, int32_t id);          /* SVM_DelCbSvr */
extern void func_00564fe8(int32_t svtype, int32_t id, uint32_t func, uint32_t obj, uint32_t name); /* SVM_SetCbSvr: func is a guest code address (p4_fn_h2g_sig), obj and name guest words */
extern void *func_00532788(void *work, int32_t size);               /* ACSSND create: the object, a host pointer */
extern int32_t func_00532818(void *snd, const int32_t *prm, void *work, int32_t size);
extern void func_005327f0(void *snd);
extern void func_00532d30(void *snd);                              /* ACSSND_Finish: src/cri/nadx_acs.c (the object is a host pointer in its row) */
extern int32_t func_00532e08(uint32_t snd);   /* decomp leaf: the object's guest address */
extern void func_00533cc0(uint32_t snd);
extern int8_t func_00533230(uint32_t snd);   /* decomp leaf: an s8 getter (the compiler sign-extends the byte at each use) */
extern void func_00533ca8(void *snd, int32_t v);
extern void func_00533cd0(void *snd);                              /* ACSSND per-frame step */
extern void func_005353a8(void *fdr);                              /* highlight state machine: src/cri/nadx_acs.c (the block is a host pointer in its row) */
extern int32_t func_00531a10(uint32_t msg);                        /* ACS error report: the decomp's thunk into ADXERR_CallErrFunc1 (Persona 4 0x004bd6a0; docs/p3/twin-audit.md) */

/* ---- ACSFDR fader ------------------------------------------------------------------------- */

/* 0x00531D68: reset a fader object: all timing words 0, levels at the -96 dB floor (-960). */
void func_00531d68(uint8_t *f)
{
    W32(f, 0x28) = -960;
    f[0] = 0;
    W32(f, 4) = 0;
    W32(f, 8) = 0;
    W32(f, 0xc) = 0;
    W32(f, 0x10) = 0;
    W32(f, 0x14) = 0;
    f[0x18] = 0;
    W32(f, 0x1c) = -960;
    W32(f, 0x20) = 0;
    W32(f, 0x24) = -960;
    func_00521408(f + 0x2c, 0, 12);
    func_00521408(f + 0x38, 0, 12);
}

/* 0x00531A28: initialise a fader in `work` (at least 0x44 bytes). 0 and the error text when work is
 * NULL (0x7568c8) or too small (0x756900). */
uint8_t *func_00531a28(uint8_t *work, uint32_t size)
{
    const char *msg;

    if (work == 0) {
        msg = (const char *)P4_G2H(0x007C04A8u);
    } else {
        if (size > 0x43) {
            func_00531d68(work);
            return work;
        }
        msg = (const char *)P4_G2H(0x007C04E0u);
    }
    func_00531a10(P4_H2G(msg));
    return 0;
}

/* 0x00531A90: re-initialise a fader. */
void p3dup_func_00531a90(uint8_t *f)
{
    if (f != 0) {
        func_00531d68(f);
    }
}

/* 0x00531AB8, 0x00531AC0, 0x00531AC8: state byte, tick count, current dB*10. */
int32_t func_00531ab8(uint8_t *f)
{
    return (int8_t)f[0];
}

int32_t func_00531ac8(uint8_t *f)
{
    return W32(f, 0x1c);
}

/* 0x00531F90: linear level (0..0x316938) of a level in dB*10: 0 is full scale, -960 is silence.
 * Curve 1: 0x316938 * log(-v) / log(960); any other curve: 0x316938 * 10^(v/200). Single-precision
 * steps, as retail computes them with its soft-float double helpers. */
int32_t func_00531f90(uint8_t *f, int32_t v)
{
    float lvl;

    if (v == 0) {
        return 0x316938;
    }
    if (v == -960) {
        return 0;
    }
    if (B8(f, 0x18) == 1) {
        float den = (float)p4pc_ee_log10(960.0);
        float num = (float)p4pc_ee_log10((double)(-v));

        lvl = (float)0x316938 * num / den;
    } else {
        lvl = (float)p4pc_ee_pow(10.0, (double)((float)v / 200.0f));
        lvl = lvl * 3238200.0f;
    }
    if (!(0.0f < lvl)) {
        lvl = 0.0f;
    }
    if (!(lvl < 3238200.0f)) {
        lvl = 3238200.0f;
    }
    return (int32_t)lvl;
}

/* 0x00531E60: dB*10 (0 full scale, -960 silence) of a linear level 0..0x316938, the inverse of
 * func_00531f90: curve 0 is 200 * log10(level / 0x316938), curve 1 is -(10 ^ (log10(960) * (0x316938 -
 * level) / 0x316938)); both clamped to -960..0. Single-precision steps with the double log and pow of
 * the retail soft-float helpers. */
int32_t func_00531e60(uint8_t *f, int32_t level)
{
    float r;

    if (level == 0) {
        return -960;
    }
    if (level == 0x316938) {
        return 0;
    }
    if (B8(f, 0x18) == 1) {
        float l960 = (float)p4pc_ee_log10(960.0);
        float u = l960 * (float)(0x316938 - level) / 3238200.0f;

        r = -(float)p4pc_ee_pow(10.0, (double)u);
    } else {
        float x = (float)level / 3238200.0f;

        r = (float)(p4pc_ee_log10((double)x) * 200.0);
    }
    if (!(-960.0f < r)) {
        r = -960.0f;
    }
    if (!(r < 0.0f)) {
        r = 0.0f;
    }
    return (int32_t)r;
}

/* 0x005320B8 and 0x005320E8: call the fade-start hook (function +0x2c, arguments +0x30 and +0x34) and
 * the fade-end hook (function +0x38, arguments +0x3c and +0x40). 1 when the hook is set. */
int32_t func_005320b8(uint8_t *f)
{
    void (*cb)(uint32_t, uint32_t) = (void (*)(uint32_t, uint32_t))p4_fn_g2h_sig(U32(f, 0x2c), P4_SIG(2, 0, 0, 0, 0, 0, 0, 0));

    if (cb == 0) {
        return 0;
    }
    cb(U32(f, 0x30), U32(f, 0x34));
    return 1;
}

int32_t func_005320e8(uint8_t *f)
{
    void (*cb)(uint32_t, uint32_t) = (void (*)(uint32_t, uint32_t))p4_fn_g2h_sig(U32(f, 0x38), P4_SIG(2, 0, 0, 0, 0, 0, 0, 0));

    if (cb == 0) {
        return 0;
    }
    cb(U32(f, 0x3c), U32(f, 0x40));
    return 1;
}

/* 0x00531AD0: set the current level and its linear value. */
void func_00531ad0(uint8_t *f, int32_t v)
{
    W32(f, 0x1c) = v;
    W32(f, 0x20) = func_00531f90(f, v);
}

/* 0x00531DD8: linear step per tick from level `from` to level `to` over `steps` ticks; the full
 * scale value when steps <= 0. */
int32_t func_00531dd8(uint8_t *f, int32_t from, int32_t to, int32_t steps)
{
    if (steps > 0) {
        int32_t a = func_00531f90(f, to);
        int32_t b = func_00531f90(f, from);

        return (a - b) / steps;
    }
    return 0x316938;
}

/* 0x00531B00: start a fade to level `to` over `steps` ticks (a4 is kept at +0x14, a3 at +0x10). With
 * no ticks the fade completes at once (state 2, level set by func_00531ad0). */
void func_00531b00(uint8_t *f, int32_t to, int32_t steps, int32_t a3, int32_t a4)
{
    int32_t prev = W32(f, 0x24);
    int32_t cur = W32(f, 0x1c);

    W32(f, 0x24) = to;
    W32(f, 0x28) = prev;
    W32(f, 4) = func_00531dd8(f, cur, to, steps);
    W32(f, 0x10) = a3;
    W32(f, 0x14) = a4;
    W32(f, 8) = 0;
    W32(f, 0xc) = 0;
    if (steps > 0) {
        f[0] = 1;
        return;
    }
    f[0] = 2;
    func_00531ad0(f, to);
}

/* 0x00531BC0: reverse the fade: swap target and previous level, negate the step; state 3 becomes 2. */
void func_00531bc0(uint8_t *f)
{
    int32_t cur_target = W32(f, 0x24);
    int32_t prev = W32(f, 0x28);

    W32(f, 4) = -W32(f, 4);
    W32(f, 0x24) = prev;
    W32(f, 0x28) = cur_target;
    if (f[0] == 3) {
        f[0] = 2;
    }
}

/* ---- ACSSVR ------------------------------------------------------------------------------ */

/* 0x005351B0: the server is initialised (init count > 0). */
int32_t func_005351b0(uint8_t *svr)
{
    return 0 < W32(svr, 0xa4);
}

/* 0x00535178: clear the handle table and the counters. */
void func_00535178(uint8_t *svr)
{
    int32_t i;

    for (i = 15; i >= 0; i--) {
        U32(svr, i * 4) = 0;
    }
    W32(svr, 0xac) = 0;
    W32(svr, 0xa4) = 0;
    W32(svr, 0xa8) = 0;
}

/* 0x005355B8: initialise the 0x60-byte fader block (head pointers, 0x44-byte work area, fade
 * limits 30/60/120). */
void func_005355b8(uint8_t *blk)
{
    U32(blk, 0) = 0;
    U32(blk, 4) = 0;
    func_00521408(blk + 8, 0, 0x44);
    U32(blk, 0x4c) = 0;
    U32(blk, 0x54) = 0x1e;
    U32(blk, 0x5c) = 0x78;
    U32(blk, 0x58) = 0x3c;
    blk[0x50] = 0;
}

/* 0x005351E8: set up the fader block at `blk` (size must be at least 0x60). */
uint8_t *func_005351e8(uint8_t *blk, uint32_t size)
{
    const char *msg;

    if (blk == 0) {
        msg = (const char *)P4_G2H(0x007C1078u);
    } else {
        if (size > 0x5f) {
            func_005355b8(blk);
            return blk;
        }
        msg = (const char *)P4_G2H(0x007C10B0u);
    }
    func_00531a10(P4_H2G(msg));
    return 0;
}

/* 0x00535250: clear a fader block. */
void p3dup_func_00535250(uint8_t *blk)
{
    if (blk != 0) {
        func_005355b8(blk);
    }
}

/* 0x00535278: create the fader object in the block (at +8, 0x44 bytes) and start it at level 0 with
 * no fade. 1 on success. */
int32_t func_00535278(uint8_t *blk)
{
    const char *msg;

    if (U32(blk, 4) != 0) {
        msg = (const char *)P4_G2H(0x007C10E8u);
    } else {
        uint8_t *fdr = func_00531a28(blk + 8, 0x44);

        U32(blk, 4) = P4_H2G(fdr);
        msg = (const char *)P4_G2H(0x007C1118u);
        if (fdr != 0) {
            func_00531b00(fdr, 0, 0, 0, 0);
            return 1;
        }
    }
    func_00531a10(P4_H2G(msg));
    return 0;
}

/* 0x005352F8: release the fader object of a block. */
void func_005352f8(uint8_t *blk)
{
    if (U32(blk, 4) != 0) {
        func_00531a90((uint8_t *)P4_G2H(U32(blk, 4)));
        U32(blk, 4) = 0;
    }
}

/* 0x005353A0: store the owner pointer at the head of the block. */
void func_005353a0(uint32_t *blk, uint32_t owner)
{
    blk[0] = owner;
}

/* 0x00535170: the fader block of a server. */
uint32_t p3dup_func_00535170(uint8_t *svr)
{
    return U32(svr, 0x40);
}

/* 0x00535330, 0x00535340, 0x00535348, 0x00535350, 0x004c0fe8: voice-highlight switch in the block
 * (+0x4c), its mode byte (+0x50) and the fader level of the block's fader. */
void ACSVHL_EnableVoiceHighlight(uint8_t *blk)
{
    W32(blk, 0x4c) = 1;
}

void p3dup_func_00535340(uint8_t *blk)
{
    W32(blk, 0x4c) = 0;
}

int32_t func_00535348(uint8_t *blk)
{
    return W32(blk, 0x4c);
}

int32_t func_00535350(uint8_t *blk)
{
    return B8(blk, 0x50);
}

int32_t func_00535358(uint8_t *blk)
{
    return func_00531ac8((uint8_t *)P4_G2H(U32(blk, 4)));
}

/* 0x00534DB0 ACSSVR_DestroySnd(svr, snd): destroy a sound handle and clear its slot. */
void ACSSVR_DestroySnd(uint8_t *svr, uint8_t *snd)
{
    int32_t i;

    if (snd == 0) {
        return;
    }
    func_00532d30(snd);
    for (i = 0; i < 16; i++) {
        if ((uint8_t *)P4_G2H(U32(svr, i * 4)) == snd) {
            func_005327f0(snd);
            U32(svr, i * 4) = 0;
            return;
        }
    }
}

/* 0x00534B60 ACSSVR_Finish: drop one init level; on the last (or when init was in progress) destroy
 * every sound, release the fader block, and remove the SVM server entries. A negative count
 * reports the error text at 0x7573b0. */
void ACSSVR_Finish(uint8_t *svr)
{
    int32_t prog = W32(svr, 0xa8);
    int32_t cnt;
    int32_t i;

    if (prog == 0) {
        W32(svr, 0xa4) = W32(svr, 0xa4) - 1;
    }
    cnt = W32(svr, 0xa4);
    if (cnt < 0) {
        func_00531a10(0x007C0F90u);
        return;
    }
    if (cnt != 0 && prog != 1) {
        return;
    }
    for (i = 0; i < 16; i++) {
        ACSSVR_DestroySnd(svr, (uint8_t *)P4_G2H(U32(svr, i * 4)));
    }
    if (U32(svr, 0x40) != 0) {
        func_005352f8((uint8_t *)P4_G2H(U32(svr, 0x40)));
        func_00535250((uint8_t *)P4_G2H(U32(svr, 0x40)));
        U32(svr, 0x40) = 0;
    }
    func_00564ef8(2, 4);
    func_00564ef8(5, W32(svr, 0xac));
    func_00552760();
    func_0053ec20();
    W32(svr, 0xa8) = 0;
}

extern uint32_t func_005351c0(uint8_t *svr);

/* 0x00534A88 ACSSVR_Init: first init sets up the ADXF and aixp libraries, registers the server's
 * ExecAll as SVM vsync-type callback 4 and creates the fader block (0x60 bytes at +0x44). Later
 * inits only count. 1 on success, 0 when the fader cannot be created (the server is finished again). */
uint32_t ACSSVR_Init(uint8_t *svr)
{
    int32_t cnt;

    if (func_005351b0(svr)) {
        cnt = W32(svr, 0xa4);
    } else if (W32(svr, 0xa8) != 0) {
        cnt = W32(svr, 0xa4);
    } else {
        uint8_t *blk;

        func_00535178(svr);
        W32(svr, 0xa8) = 1;
        func_0053ea90();
        func_005526b0();
        func_00564fe8(2, 4, p4_fn_h2g_sig((const void *)func_005351c0, "ip"), P4_H2G(svr), 0x007C0F48u);
        blk = func_005351e8(svr + 0x44, 0x60);
        U32(svr, 0x40) = P4_H2G(blk);
        if (!func_00535278(blk)) {
            func_00531a10(0x007C0F58u);
            ACSSVR_Finish(svr);
            return 0;
        }
        func_005353a0((uint32_t *)P4_G2H(U32(svr, 0x40)), P4_H2G(svr));
        W32(svr, 0xa8) = 0;
        cnt = W32(svr, 0xa4);
    }
    W32(svr, 0xa4) = cnt + 1;
    return 1;
}

/* 0x00534C98 ACSSVR_CreatSnd(svr, a1, work, size): take the first free handle slot, create the sound
 * in `work` (0xd0 bytes of it) and set it up with the rest. 0 and the error text on failure. */
uint32_t ACSSVR_CreatSnd(uint8_t *svr, int32_t a1, uint8_t *work, int32_t size)
{
    uint32_t snd = 0;
    int32_t i;
    const char *msg;

    if (!func_005351b0(svr)) {
        func_00531a10(0x007C0FC8u);
        return 0;
    }
    for (i = 0; i < 16; i++) {
        if (U32(svr, i * 4) == 0) {
            snd = P4_H2G(func_00532788(work, size));
            work += 0xd0;
            size -= 0xd0;
            U32(svr, i * 4) = snd;
            break;
        }
    }
    if (i == 16) {
        msg = (const char *)P4_G2H(0x007C0FF8u);
    } else {
        if (func_00532818((void *)P4_G2H(snd), (const int32_t *)P4_G2H(a1), work, size) != 0) {
            return snd;
        }
        msg = (const char *)P4_G2H(0x007C1038u);
    }
    if (getenv("P4PC_ACS_LOG")) {
        fputs("[acs] ACSSVR_CreatSnd failed: ", stderr);
        fputs(msg, stderr);
        fputc(10, stderr);
    }
    func_00531a10(P4_H2G(msg));
    ACSSVR_DestroySnd(svr, (uint8_t *)P4_G2H(snd));
    return 0;
}

/* 0x005350D0 ACSSVR_ExecHndl(svr, snd): one server step of one sound: update it, and while the
 * server's voice highlight is on and the sound is in state 1, push the fader level into it. */
void ACSSVR_ExecHndl(uint8_t *svr, uint8_t *snd)
{
    uint8_t *fdr;

    if (!func_005351b0(svr)) {
        return;
    }
    if (func_00532e08(P4_H2G(snd)) == 0) {
        return;
    }
    func_00533cc0(P4_H2G(snd));
    fdr = (uint8_t *)P4_G2H(U32(svr, 0x40));
    if (func_00535348(fdr) != 0 && func_00535350(fdr) != 0 && func_00533230(P4_H2G(snd)) == 1) {
        func_00533ca8(snd, func_00535358(fdr));
    }
    func_00533cd0(snd);
}

/* 0x00535050: the server's ExecAll: run the highlight fade (when on), then every live handle. */
void func_00535050(uint8_t *svr)
{
    int32_t i;

    if (!func_005351b0(svr)) {
        return;
    }
    if (func_00535348((uint8_t *)P4_G2H(U32(svr, 0x40))) != 0) {
        func_005353a8(P4_G2H(U32(svr, 0x40)));
    }
    for (i = 0; i < 16; i++) {
        uint32_t snd = U32(svr, i * 4);

        if (snd != 0) {
            ACSSVR_ExecHndl(svr, (uint8_t *)P4_G2H(snd));
        }
    }
}

/* 0x005351C0: SVM vsync-type server callback: ExecAll over the server object; 1 when it ran. */
uint32_t func_005351c0(uint8_t *svr)
{
    uint32_t ran = 0;

    if (svr != 0) {
        func_00535050(svr);
        ran = 1;
    }
    return ran;
}
