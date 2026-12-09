/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ACS (CRI's audio control server, subsystem "acs", nadx.h): the functions of the ACS sound object and server that had no hand port,
 * written from the retail instructions on the retail objects. The ACSSND object (layout in acssnd.c) holds up to two voice objects (+0), one
 * 12-byte slot a voice from +24 (voice, state bytes, fader), the current voice (+8) and index (+16), and the server's voice-highlight block
 * (acs.c; +0 the table of the 16 sound handles, +4 its fader) is driven by the state machine at 0x005353a8.
 *
 * The voice objects are called through their vtables: slot 1 (+4) finish, 7 (+28) pause, 8 (+32) and 9 (+36) status. */
#include <stdint.h>
#include <string.h>

#include "cri_mem.h"
#include "nadx.h"

#define NADX_MSG 0x007C0000u
#define NADX_ACSVR_ARG 0x00793F44u /* the data-image word that holds the ACS server object */

extern void func_005319c8(void);                           /* ACS lock */
extern void func_005319e0(void);                           /* ACS unlock, below */
extern void func_00564a38(void);                           /* the SVM unlock behind it */
extern void func_00531a10(uint32_t msg);                   /* ACS error report (a guest address) */
extern void func_00531a90(void *fader);                    /* re-initialise a fader */
extern int32_t func_00531ab8(void *fader);                 /* fader state */
extern void func_00531b00(void *fader, int32_t to, int32_t steps, int32_t a3, int32_t a4);
extern void func_00531c00(void *fader);                    /* one tick of a fader */
extern int32_t func_00532e08(uint32_t snd);                /* the decomp's leaf: the object's flag */
extern int8_t func_00533230(uint32_t snd);                 /* the decomp's leaf: the object's kind */
extern void func_00532180(void *voice);                    /* mono voice object destroy */
extern void func_005324c0(void *voice);                    /* stereo voice object destroy */
extern void func_00535610(void *blk, int32_t state);       /* the highlight block's state byte */
extern int32_t func_00535618(void *blk);                   /* ticks to return the fader to full level (+0x54) */
extern int32_t func_00535668(void *blk);                   /* the same with +0x58 */
extern int32_t func_00549480(int32_t adxt, int32_t vol);   /* ADXT_SetOutVol under the ADX lock (a translation) */
extern int32_t func_00539818(void);
extern int32_t func_00539830(void);

extern void func_0054a138(void *adxt, int32_t flag);       /* ADXT_SetLpFlg under the ADX lock */
extern int32_t func_00535170(int32_t svr);                 /* the server's fader block (the decomp's leaf: guest words) */
extern void func_00535370(void *blk, int32_t v);
extern void func_00535378(void *blk, int32_t v);
extern void func_00535380(void *blk, int32_t v);
extern void func_00533238(void *snd, int32_t vol);         /* ACSSND_SetOutVol (the hand port, acssnd.c) */
extern void *func_00533880(void *snd, int32_t i);          /* ACSSND_GetAdxt (the hand port) */
extern void func_00533558(void *snd, int32_t v);
extern void func_00533560(void *snd, int32_t v);
extern void func_00533568(void *snd, int32_t v);
extern void func_00533588(void *snd, int32_t v);
extern void func_00533598(void *snd, int32_t v);
extern int32_t func_005331a8(void *snd);                   /* ACSSND_GetStat, below */
extern int32_t func_00533160(void *snd);                   /* ACSSND_GetStatPause, below */

static void report(uint32_t off)
{
    func_00531a10(NADX_MSG + off);
}

static uint32_t vslot(void *obj, int off)
{
    return ((uint32_t *)P4_G2H(*(uint32_t *)obj))[off / 4];
}

static void vcall_v1(void *obj, int off)
{
    ((void (*)(void *))p4_fn_g2h_sig(vslot(obj, off), P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(obj);
}

static void vcall_v2(void *obj, int off, int32_t a)
{
    ((void (*)(void *, int32_t))p4_fn_g2h_sig(vslot(obj, off), P4_SIG(2, 0, 1, 0, 0, 0, 0, 0)))(obj, a);
}

static int32_t vcall_i1(void *obj, int off)
{
    return ((int32_t(*)(void *))p4_fn_g2h_sig(vslot(obj, off), P4_SIG(1, 0, 1, 0, 0, 0, 0, 0)))(obj);
}

/* ---------------------------------------------------------------- small ones */

/* The ACS unlock: the SVM unlock hook. */
void func_005319e0(void)
{
    func_00564a38();
}

/* A voice object's volume: the ADXT behind it (+4) gets it, not below -96 dB (-960). */
int32_t func_00532380(void *voice, int32_t vol)
{
    if (vol < -960)
        vol = -960;
    return func_00549480((int32_t)S32(voice, 4), vol);
}

/* A voice object's loop flag: ADXT_SetLpFlg on its ADXT (+4). The flag arrives in a1 of the retail slot and goes on untouched (see the
 * junk-argument note in docs/p3/AUDIO-NATIVE.md). */
void func_00532420(void *voice, int32_t flag)
{
    func_0054a138(P4_G2H(P32(voice, 4)), flag);
}

/* A voice object's ADXT handle (a guest word). */
int32_t func_00532438(void *voice)
{
    return S32(voice, 4);
}

/* ACSSND_Pause(snd, sw): the pause switch on every voice, then in the object (+0x60). */
void func_005330a8(void *snd, int32_t sw)
{
    int32_t i;

    if (S32(snd, 80) == 0) {
        report(0xA60);
        return;
    }
    func_005319c8();
    p3nat_cover("ACS Pause");
    for (i = 0; i < S32(snd, 160); i++)
        vcall_v2(P4_G2H(P32(snd, 24 + 12 * i)), 28, sw);
    S32(snd, 96) = sw;
    func_005319e0();
}

/* ACSSND_GetStatPause: the current voice's pause state; 4 when the object is not initialised. */
int32_t func_00533160(void *snd)
{
    if (S32(snd, 80) == 0) {
        report(0xA90);
        return 4;
    }
    return vcall_i1(P4_G2H(P32(snd, 8)), 32);
}

/* ACSSND_GetStat: the current voice's play state; 4 when the object is not initialised. */
int32_t func_005331a8(void *snd)
{
    if (S32(snd, 80) == 0) {
        report(0xAC8);
        return 4;
    }
    return vcall_i1(P4_G2H(P32(snd, 8)), 36);
}

/* ACSSND_Finish: take the object apart: every fader re-initialised, every voice finished and destroyed (the stereo kind when +0x94 is set,
 * else the mono one); the init flags cleared first. An object that was neither set up nor being set up is left alone. */
void func_00532d30(void *snd)
{
    int32_t i;

    if (S32(snd, 80) != 1 && S32(snd, 84) != 1)
        return;
    S32(snd, 80) = 0;
    S32(snd, 84) = 0;
    for (i = 0; i < S32(snd, 160); i++) {
        uint32_t voice = P32(snd, 4 * i);

        func_00531a90(P4_G2H(P32(snd, 32 + 12 * i)));
        if (voice != 0) {
            void *v = P4_G2H(voice);

            vcall_v1(v, 4);
            if (S32(snd, 148) != 0) {
                p3nat_cover("ACS Finish: stereo voice object");
                func_005324c0(v);
            } else {
                p3nat_cover("ACS Finish: mono voice object");
                func_00532180(v);
            }
        }
    }
}

/* Setters of the object's fade parameters and the server's highlight block (offsets in the names of acssnd.c / acs.c). */
void func_00533558(void *snd, int32_t v) { S32(snd, 168) = v; }
void func_00533560(void *snd, int32_t v) { S32(snd, 172) = v; }
void func_00533568(void *snd, int32_t v) { S32(snd, 176) = v; }
void func_00533588(void *snd, int32_t v) { S32(snd, 180) = v; }
void func_00533598(void *snd, int32_t v) { S32(snd, 184) = v; }
void func_00535370(void *blk, int32_t v) { S32(blk, 84) = v; }
void func_00535378(void *blk, int32_t v) { S32(blk, 88) = v; }
void func_00535380(void *blk, int32_t v) { S32(blk, 92) = v; }
void func_00535da8(void *amp, int32_t v) { S32(amp, 32) = v; }

/* Add to the frame step's counter (+0xc4) and mark it used (+0xc8); returns the new sum. */
int32_t func_00533ca8(void *snd, int32_t n)
{
    int32_t sum = S32(snd, 196) + n;

    S32(snd, 200) = 1;
    S32(snd, 196) = sum;
    return sum;
}

/* ADXAMP_Destroy: clear the 48-byte amplifier object under the ADX lock. */
void func_00535888(void *amp)
{
    if (amp == NULL)
        return;
    func_00539818();
    memset(amp, 0, 48);
    func_00539830();
}

/* ---------------------------------------------------------------- the voice-highlight state machine */

/* The server's highlight block (blk: +0 the table of the 16 sound handles, +4 its fader, +0x50 the state byte, +0x54 / +0x58 / +0x5c the
 * fade times). `flag` is set when a handle that plays (state 1 or 2 of a stream-style object) is not paused. The block's state (0 idle,
 * 1 faded down, 2 waiting, 3 returning) then moves the fader: with a playing voice it goes to -(+0x5c) over +0x54 ticks, without one back to
 * 0 over the ticks it needs, and the fader ticks once. */
void func_005353a8(void *blk)
{
    int32_t i, flag = 0;
    int8_t state;
    void *fader;

    for (i = 0; i < 16; i++) {
        uint32_t table = P32(blk, 0), snd_g = *(uint32_t *)P4_G2H(table + 4u * (uint32_t)i);
        void *snd;
        int32_t stat;

        if (snd_g == 0)
            continue;
        snd = P4_G2H(snd_g);
        if (func_00532e08(snd_g) == 0)
            continue;
        if (func_00533230(snd_g) != 2)
            continue;
        stat = func_005331a8(snd);
        if ((uint32_t)stat >= 5)
            continue;
        if (stat == 1 || stat == 2) {
            if (func_00533160(snd) == 0)
                flag = 1;
        }
    }
    fader = P4_G2H(P32(blk, 4));
    state = S8(blk, 80);
    if (state == 0) {
        if (flag == 1) {
            p3nat_cover("ACS highlight: idle, a voice plays: fade down");
            func_00531b00(fader, -S32(blk, 92), S32(blk, 84), 0, 0);
            func_00535610(blk, 1);
        }
    } else if (state == 1) {
        if (flag == 0) {
            p3nat_cover("ACS highlight: faded down, no voice: fade back");
            func_00531b00(fader, 0, func_00535618(blk), 0, 0);
            func_00535610(blk, 3);
        } else if (func_00531ab8(fader) == 0) {
            p3nat_cover("ACS highlight: faded down, waiting");
            func_00535610(blk, 2);
        }
    } else if (state == 2) {
        if (flag == 0) {
            p3nat_cover("ACS highlight: waiting, no voice: fade back");
            func_00531b00(fader, 0, S32(blk, 88), 0, 0);
            func_00535610(blk, 3);
        }
    } else if (state == 3) {
        if (flag == 1) {
            int32_t steps = func_00535668(blk);

            p3nat_cover("ACS highlight: returning, a voice plays again");
            func_00531b00(fader, -S32(blk, 92), steps, 0, 0);
            func_00535610(blk, 1);
        } else if (func_00531ab8(fader) == 0) {
            p3nat_cover("ACS highlight: back to idle");
            func_00535610(blk, 0);
        }
    }
    func_00531c00(P4_G2H(P32(blk, 4)));
}

/* ---------------------------------------------------------------- the exported API entries (retail kept them as thunks and short wrappers) */

int32_t func_0054d148(void *snd) { return func_005331a8(snd); }                       /* ACSSND_GetStat */
void func_0054d1a8(void *snd, int32_t vol) { func_00533238(snd, vol); }               /* ACSSND_SetOutVol */
void func_0054d220(void *snd, int32_t v) { func_00533558(snd, v); }
void func_0054d238(void *snd, int32_t v) { func_00533560(snd, v); }
void func_0054d250(void *snd, int32_t v) { func_00533568(snd, v); }
void func_0054d2b0(void *snd, int32_t v) { func_00533588(snd, v); }
void func_0054d2e0(void *snd, int32_t v) { func_00533598(snd, v); }
int32_t func_0054d3a8(void *snd, int32_t i) { return (int32_t)P4_H2G(func_00533880(snd, i)); }   /* ACSSND_GetAdxt: a guest word */

/* The server's highlight block parameters, set through the server object of the data image; each returns the block. */
int32_t func_0054d4b8(int32_t v)
{
    int32_t blk = func_00535170((int32_t)P4_G32(NADX_ACSVR_ARG));

    func_00535370(P4_G2H(blk), v);
    return blk;
}

int32_t func_0054d4f0(int32_t v)
{
    int32_t blk = func_00535170((int32_t)P4_G32(NADX_ACSVR_ARG));

    func_00535378(P4_G2H(blk), v);
    return blk;
}

int32_t func_0054d528(int32_t v)
{
    int32_t blk = func_00535170((int32_t)P4_G32(NADX_ACSVR_ARG));

    func_00535380(P4_G2H(blk), v);
    return blk;
}
