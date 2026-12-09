/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* ADXT start entry points and ADX key/adjust helpers the re4 tree has no retail-addressed C for,
 * translated from the retail asm. The ADXT start functions only record what to play in the handle
 * (the file name or the memory joint, the range, status 1, the start request byte +0xac); the
 * server (re4 adxt_start_stm, 0x00548410) binds the stream when it sees the request.
 *
 * ADXT handle offsets used (see decomp re4/adx_t.h): +1 status, +2 input kind (0 file name, 1 file
 * range from a partition, 2 memory), +4 decoder, +8 stream controller, +0x60 error code, +0xac
 * start request, +0xb0 end of the file ring buffer (scratch for the file name), +0xb4 pending file
 * name, +0xb8 pending directory, +0xbc pending offset, +0xc0 pending sector count.
 *
 * The four wrappers 0x0054B088, 0x0054B2E8, 0x0054B3A0 and 0x0054B4D0 are the entries of the ACSSND
 * voice vtable (start A..D: file name, partition file, memory with a length, memory table entry).
 */
#include <stdint.h>
#include <string.h>
/* Persona 3: the decomp's verified C defines these (docs/p3/native-duplicates.md); the port's translation of each is p3dup_<name>. */
void func_00542f70(uint8_t *sjd, uint32_t fn, uint32_t obj);
void func_0054b088(uint8_t *adxt, int32_t patid, int32_t fid);
void func_0054b2e8(uint8_t *adxt, const char *fname);
void func_0054b3a0(uint8_t *adxt, void *data, int32_t len);
void func_0054b4d0(uint8_t *adxt, uint8_t *acx, int32_t no);

#define W32(p, off) (*(int32_t *)((uint8_t *)(p) + (off)))
#define U32(p, off) (*(uint32_t *)((uint8_t *)(p) + (off)))
#define M32(a) (*(volatile int32_t *)P4_G2H(a))
#define M16(a) (*(volatile int16_t *)P4_G2H(a))

extern void func_00539848(void);                                   /* ADX lock (empty) */
extern void func_00539850(void);                                   /* ADX unlock (empty) */
extern void func_00539818(void);                                   /* SVM lock */
extern void func_00539830(void);                                   /* SVM unlock */
extern void func_0053ae08(const char *msg);                        /* ADX error report */
extern void func_0053ae60(const char *msg, const char *arg);       /* ADXERR_CallErrFunc2 */
extern void func_0053afd8(int32_t a, int32_t b, char *buf, int32_t len); /* ADXERR_ItoA2 */
extern int32_t func_0053dd98(int32_t ptid, int32_t member, char *name, int32_t *dir, int32_t *start, int32_t *length);
extern void func_005383f8(uint32_t adxb, uint32_t fn, uint32_t obj);  /* ADXB_SetCbDec (decomp: register words) */
extern void func_00548318(void *adxt, void *sj);                   /* decoder start on a joint (adxt_start_sjd) */
extern void func_0054a928(void *adxt, int32_t sw);                 /* link switch */
extern uint32_t func_00561970(void *data, int32_t len);               /* SJMEM_Create */
extern int32_t func_0053a138(const uint8_t *ibuf, int32_t len, int32_t *ainflen, uint8_t *id, int16_t *vol, int16_t *pan);
extern void ADXT_Stop(void *adxt);

/* 0x0053DD10: the partition member lookup under the ADX lock. */
int32_t func_0053dd10(int32_t ptid, int32_t member, char *name, int32_t *dir, int32_t *start, int32_t *length)
{
    int32_t r;

    func_00539848();
    r = func_0053dd98(ptid, member, name, dir, start, length);
    func_00539850();
    return r;
}

/* 0x0054B230: start playing a file by name and sector range: stop the handle, keep the name in the
 * scratch area at the end of the ring buffer, record the range, status 1, input kind 0, link
 * switch cleared. Error text 0x007C2F50 for a NULL handle or name. */
void func_0054b230(uint8_t *adxt, const char *fname, int32_t ofst, int32_t nsct)
{
    if (adxt == 0 || fname == 0) {
        func_0053ae08((const char *)P4_G2H(0x007C2F50u));
        return;
    }
    ADXT_Stop(adxt);
    strcpy((char *)P4_G2H(U32(adxt, 0xb0)), fname);
    W32(adxt, 0xbc) = ofst;
    W32(adxt, 0xc0) = nsct;
    W32(adxt, 0xb4) = W32(adxt, 0xb0);
    adxt[0xac] = 1;
    W32(adxt, 0xb8) = 0;
    adxt[1] = 1;
    adxt[2] = 0;
    func_0054a928(adxt, 0);
}

/* 0x0054B328 / 0x0054B2E8: the whole file (offset 0, 0xfffff sectors). */
void func_0054b328(uint8_t *adxt, const char *fname)
{
    func_0054b230(adxt, fname, 0, 0xfffff);
}

void p3dup_func_0054b2e8(uint8_t *adxt, const char *fname)
{
    func_00539848();
    func_0054b328(adxt, fname);
    func_00539850();
}

/* 0x0054B0D8 / 0x0054B088: start a partition file (patid, fid): the lookup writes the name into the
 * ring buffer's scratch area and returns directory, offset and length. Found with a stream
 * controller: recorded, status 1, input kind 1. Found without one: "ADXT_StartAfs: can't open"
 * (0x007C2F28) with the "patid fid" text, error code 0xffff, status 6. Not found: nothing. Error text
 * 0x007C2EF8 for a NULL handle. */
void func_0054b0d8(uint8_t *adxt, int32_t patid, int32_t fid)
{
    int32_t dir;
    int32_t ofst;
    int32_t nsct;
    char msg[16];

    if (adxt == 0) {
        func_0053ae08((const char *)P4_G2H(0x007C2EF8u));
        return;
    }
    ADXT_Stop(adxt);
    if (func_0053dd10(patid, fid, (char *)P4_G2H(U32(adxt, 0xb0)), &dir, &ofst, &nsct) != 0) {
        return;
    }
    if (W32(adxt, 8) == 0) {
        func_0053afd8(patid, fid, msg, 16);
        func_0053ae60((const char *)P4_G2H(0x007C2F28u), msg);
        *(uint16_t *)(adxt + 0x60) = 0xffff;
        adxt[1] = 6;
        return;
    }
    W32(adxt, 0xb8) = dir;
    W32(adxt, 0xb4) = W32(adxt, 0xb0);
    W32(adxt, 0xbc) = ofst;
    W32(adxt, 0xc0) = nsct;
    adxt[2] = 1;
    adxt[1] = 1;
    adxt[0xac] = 1;
    func_0054a928(adxt, 0);
}

void p3dup_func_0054b088(uint8_t *adxt, int32_t patid, int32_t fid)
{
    func_00539848();
    func_0054b0d8(adxt, patid, fid);
    func_00539850();
}

/* 0x0054B3F0 / 0x0054B3A0: start from memory (data, length >= 0): stop, take the SVM lock, make a
 * memory stream joint, start the decoder on it, input kind 2, link switch cleared. 0x007C2F80 for a
 * bad argument, 0x007C2FB0 when the joint cannot be made. */
void func_0054b3f0(uint8_t *adxt, void *data, int32_t len)
{
    void *sj;

    if (adxt == 0 || data == 0 || len < 0) {
        func_0053ae08((const char *)P4_G2H(0x007C2F80u));
        return;
    }
    ADXT_Stop(adxt);
    func_00539818();
    sj = P4_G2H(func_00561970(data, len));
    if (sj == 0) {
        func_00539830();
        func_0053ae08((const char *)P4_G2H(0x007C2FB0u));
        return;
    }
    func_00548318(adxt, sj);
    adxt[2] = 2;
    func_0054a928(adxt, 0);
    func_00539830();
}

void p3dup_func_0054b3a0(uint8_t *adxt, void *data, int32_t len)
{
    func_00539848();
    func_0054b3f0(adxt, data, len);
    func_00539850();
}

static uint32_t bswap(uint32_t v)
{
    return (v >> 24) | (v << 24) | ((v & 0xff00) << 8) | ((v >> 8) & 0xff00);
}

/* 0x0054B520 / 0x0054B4D0: start entry `no` of an ACX table (big-endian count at +4, then offset
 * and size pairs from +8): the entry is played from memory like func_0054b3f0 with the largest length.
 * 0x007C2FE0 for a bad argument, 0x007C3010 when the joint cannot be made; an entry number outside
 * the table does nothing after the stop. */
void func_0054b520(uint8_t *adxt, uint8_t *acx, int32_t no)
{
    void *sj;

    if (adxt == 0 || acx == 0 || no < 0) {
        func_0053ae08((const char *)P4_G2H(0x007C2FE0u));
        return;
    }
    ADXT_Stop(adxt);
    if (!(no < (int32_t)bswap(U32(acx, 4)) && no >= 0)) {
        return;
    }
    func_00539818();
    sj = P4_G2H(func_00561970(acx + bswap(U32(acx, 8 + no * 8)), 0x40000000));
    if (sj == 0) {
        func_00539830();
        func_0053ae08((const char *)P4_G2H(0x007C3010u));
        return;
    }
    func_00548318(adxt, sj);
    adxt[2] = 2;
    func_0054a928(adxt, 0);
    func_00539830();
}

void p3dup_func_0054b4d0(uint8_t *adxt, uint8_t *acx, int32_t no)
{
    func_00539848();
    func_0054b520(adxt, acx, no);
    func_00539850();
}

/* 0x004c3178: the ADX key table's use count (the word at 0x007838CC) goes up by one; returns 0. The
 * partner at 0x004c3198 takes it down. */
int32_t func_005374e8(void)
{
    M32(0x007838CC) = M32(0x007838CC) + 1;
    return 0;
}

/* 0x004c31b8: the three 16-bit ADX keys of a string. Each key starts from its seed word
 * (0x007577d8, 0x007579d8, 0x00757bd8) and for every character takes
 * table[(key * mult[char]) % 1024] (tables at 0x007C11B8 and 0x007576d8, signed 16-bit, the
 * remainder keeps the dividend's sign). Keys are 0 for an empty string. The tables are set up by
 * func_005374e8 on first use. */
void func_00537528(const char *s, int32_t n, int16_t *k0, int16_t *k1, int16_t *k2)
{
    static const uint32_t seeds[3] = { 0x007C13B8, 0x007C15B8, 0x007C17B8 };
    int16_t *out[3];
    int32_t k;

    out[0] = k0;
    out[1] = k1;
    out[2] = k2;
    if (M32(0x007838CC) == 0) {
        func_005374e8();
    }
    *k0 = 0;
    *k1 = 0;
    *k2 = 0;
    if (s == 0 && n <= 0) {
        return;
    }
    for (k = 0; k < 3; k++) {
        int16_t key = M16(seeds[k]);
        int32_t i;

        for (i = 0; i < n; i++) {
            int32_t t = (int32_t)key * (int32_t)M16(0x007C12B8 + (int32_t)(int8_t)s[i] * 2);

            key = M16(0x007C11B8 + (t % 1024) * 2);
        }
        *out[k] = key;
    }
}

/* 0x005380E0: the decoder's keys from a string (ADXB +0xa0, +0xa2, +0xa4). */
void ADXB_SetExtString(uint8_t *adxb, const char *str)
{
    int16_t k0;
    int16_t k1;
    int16_t k2;

    func_00537528(str, (int32_t)strlen(str), &k0, &k1, &k2);
    *(uint16_t *)(adxb + 0xa0) = (uint16_t)k0;
    *(uint16_t *)(adxb + 0xa4) = (uint16_t)k2;
    *(uint16_t *)(adxb + 0xa2) = (uint16_t)k1;
}

/* 0x00538148: the default keys (0x007838E4, 0x007838E6, 0x007838E8) from a string. */
void func_00538148(const char *str)
{
    func_00537528(str, (int32_t)strlen(str), (int16_t *)P4_G2H(0x007838E4), (int16_t *)P4_G2H(0x007838E6),
                  (int16_t *)P4_G2H(0x007838E8));
}

/* 0x00542F70: the decoder's callback pair on its ADXB (+4): function at +0xfc, object at +0x100. */
void p3dup_func_00542f70(uint8_t *sjd, uint32_t fn, uint32_t obj)
{
    func_005383f8(U32(sjd, 4), fn, obj);
}

/* 0x00543038: shift the decoder's sample window under the SVM lock: a positive count moves the start
 * (+0xa0) forward, a count of zero or less lengthens the end (+0xa4). Returns the count. */
int32_t ADXSJD_AdjustSmpl(uint8_t *sjd, int32_t n)
{
    func_00539818();
    if (n < 1) {
        W32(sjd, 0xa4) = W32(sjd, 0xa4) - n;
    } else {
        W32(sjd, 0xa0) = W32(sjd, 0xa0) + n;
    }
    func_00539830();
    return n;
}

/* 0x005496E0: the 16 identifier bytes of the AINF block of an ADX in memory, in the shared buffer at
 * 0x00997048, or NULL without an AINF block. */
uint8_t *adxt_GetDataIdFromMem(const uint8_t *data)
{
    int32_t ainflen;
    int16_t vol[2];
    int16_t pan[8];
    uint8_t *id = (uint8_t *)P4_G2H(0x00997048);

    func_0053a138(data, 0x800, &ainflen, id, vol, pan);
    return ainflen != 0 ? id : 0;
}
