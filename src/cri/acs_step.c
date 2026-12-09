/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* CRI ACS per-frame steps, translated from the retail asm: the fader tick (0x00531C00), the
 * voice-highlight state machine (0x004c1038) and one frame of an ACSSND (0x00533CD0). The ACSSND
 * layout is documented in acssnd.c, the fader's and the highlight block's in acs.c.
 */
#include <stdint.h>

#define W32(p, off) (*(int32_t *)((uint8_t *)(p) + (off)))
#define U32(p, off) (*(uint32_t *)((uint8_t *)(p) + (off)))
#define B8(p, off) (*(int8_t *)((uint8_t *)(p) + (off)))

extern int32_t func_00531a10(uint32_t msg);                        /* ACS error report */
extern void func_005319c8(void);                                   /* ACS lock */
extern void func_005319e0(void);                                   /* ACS unlock */
extern int32_t func_00531ab8(uint8_t *f);                          /* fader state */
extern void func_00531ad0(uint8_t *f, int32_t v);                  /* set fader level */
extern void func_00531b00(uint8_t *f, int32_t to, int32_t steps, int32_t a3, int32_t a4);
extern int32_t func_005320b8(void *f);                             /* fade start hook */
extern int32_t func_005320e8(void *f);                             /* fade end hook */
extern int32_t func_00531e60(void *f, int32_t level);              /* dB*10 of a linear level */
extern int32_t func_00532e08(uint32_t snd);   /* decomp leaf: the object's guest address */
extern int8_t func_00533230(uint32_t snd);   /* decomp leaf: an s8 getter */
extern int32_t func_005331a8(void *snd);                           /* ACSSND play phase */
extern int32_t func_00533160(void *snd);
extern void func_005347c0(void *snd);
extern void func_00534888(void *snd, void *slot);
extern void func_00535610(void *blk, int32_t state);
extern int32_t func_00535618(void *blk);
extern int32_t func_00535668(void *blk);

void func_00531c00(uint8_t *f);

/* 0x00531C00: one tick of a fader. Idle (0) does nothing; the tick count (+8) advances and nothing
 * else happens until it reaches the start delay (+0x10). State 1 then becomes 2 (func_005320b8
 * announces the start); state 2 steps the linear level (+0x20, 0..0x316938) by +4, converts it back to
 * dB*10 (func_00531e60 into +0x1c), and once that has reached the target (+0x24, from either side
 * by the step's sign, or at once with a zero step) sets the target through func_00531ad0, moves to
 * state 3 and notes the tick (+0xc); state 3 returns to idle (func_005320e8) after +0x14 ticks. */
void func_00531c00(uint8_t *f)
{
    int32_t state = func_00531ab8(f);
    int32_t tick;

    if (state == 0) {
        return;
    }
    tick = W32(f, 8) + 1;
    W32(f, 8) = tick;
    if (tick < W32(f, 0x10)) {
        return;
    }
    if (state == 1) {
        state = 2;
        f[0] = 2;
        func_005320b8(f);
    }
    if (state == 2) {
        int32_t v = W32(f, 0x20) + W32(f, 4);
        int32_t lvl;
        int32_t step;
        int32_t target;

        if (v < 0) {
            v = 0;
        }
        if (v > 0x316938) {
            v = 0x316938;
        }
        W32(f, 0x20) = v;
        lvl = func_00531e60(f, W32(f, 0x20));
        W32(f, 0x1c) = lvl;
        step = W32(f, 4);
        target = W32(f, 0x24);
        if (step == 0 || (step > 0 && !(lvl < target)) || (step < 0 && !(target < lvl))) {
            func_00531ad0(f, target);
            state = 3;
            f[0] = 3;
            W32(f, 0xc) = W32(f, 8);
        }
    }
    if (state == 3 && W32(f, 8) - W32(f, 0xc) >= W32(f, 0x14)) {
        f[0] = 0;
        func_005320e8(f);
    }
}

/* 0x005353A8 (Persona 4: 0x004c1038, the voice-highlight state machine) is not carried: Persona 3's block has another layout (the twin is `near`, not
 * identical); the function is translated from the retail code (overrides/005353a8.c, tools/mips2c/p3_cri.spec). */

/* A voice object's vtable slots the per-frame step uses: +0x24 status (2 = stopped), +0x1c stop. */
static int32_t snd_vcall0(void *obj, int32_t off)
{
    uint32_t fn = U32((uint8_t *)P4_G2H(U32(obj, 0)), off);

    return ((int32_t (*)(void *))p4_fn_g2h_sig(fn, P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(obj);
}

static void snd_vcall1(void *obj, int32_t off, int32_t a)
{
    uint32_t fn = U32((uint8_t *)P4_G2H(U32(obj, 0)), off);

    ((void (*)(void *, int32_t))p4_fn_g2h_sig(fn, P4_SIG(2, 0, 1, 0, 0, 0, 0, 0)))(obj, a);
}

/* 0x00533CD0: one frame of an ACSSND (see func_00532818 for the layout). Error text 0x757288 when it
 * is not initialised. Under the ACS lock: nothing while +0x60 is set. With +0xa4 clear (no
 * stream-style object) and +0xc8 == 1, every buffer's slot gets func_00534888. With +0xa4 == 1: a
 * pending switch (+0x64) completes once the current buffer's fader has stopped and the voice object
 * reports status 2 (it is then stopped and the switch flag cleared), after which every buffer slot
 * that is in use (byte at +0x1c) gets its fader ticked and func_00534888, and func_005347c0 runs. */
void func_00533cd0(uint8_t *snd)
{
    int32_t n;
    int32_t i;

    if (W32(snd, 0x50) == 0) {
        func_00531a10(0x007C0E68u);
        return;
    }
    func_005319c8();
    if (W32(snd, 0x60) == 1) {
        func_005319e0();
        return;
    }
    if (B8(snd, 0xa4) != 1) {
        if (W32(snd, 200) == 1) {
            for (i = 0; i < W32(snd, 0xa0); i++) {
                func_00534888(snd, snd + 0x18 + i * 12);
            }
        }
    } else {
        if (W32(snd, 0x64) != 1 || func_00531ab8((uint8_t *)P4_G2H(U32(snd, W32(snd, 0x10) * 12 + 0x20))) == 1) {
            n = W32(snd, 0xa0);
        } else {
            void *obj = (void *)P4_G2H(U32(snd, 8));

            if (snd_vcall0(obj, 0x24) != 2) {
                func_005319e0();
                return;
            }
            snd_vcall1(obj, 0x1c, 0);
            W32(snd, 0x64) = 0;
            n = W32(snd, 0xa0);
        }
        for (i = 0; i < n; i++) {
            if (B8(snd, 0x1c + i * 12) != 0) {
                func_00531c00((void *)P4_G2H(U32(snd, 0x20 + i * 12)));
                func_00534888(snd, snd + 0x18 + i * 12);
                n = W32(snd, 0xa0);
            }
        }
        func_005347c0(snd);
    }
    func_005319e0();
}
