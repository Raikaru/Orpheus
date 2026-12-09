/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native ADX decoder: the four-bit ADPCM frames of CRI's ADX files, in place of the literal translations of retail 0x0053a410 (mono),
 * 0x0053a9b8 (stereo to stereo) and 0x0053a5f0 (stereo to a mono mix) (subsystem "dec", nadx.h).
 *
 * An ADX frame is 18 bytes: a big-endian scale word (bit 15 set: the end-of-stream frame; bits 0..12 the scale less one, XORed with a running
 * key that scrambles the stream) and 32 four-bit samples, high nibble first. A sample is `nibble * scale` plus the second-order prediction
 * from the two samples before it, (c1 * y1 + c2 * y2) >> 12, saturated to 16 bits; c1 and c2 are the 12-bit fixed-point coefficients that
 * ADX_GetCoefficient (nadx_coef.c) derives from the file's cutoff and sampling rate. The key advances once per frame, per channel in stream
 * order: key = (sadd + key * smul) & 0x7fff.
 *
 * A stereo stream stores a frame of the left channel then one of the right channel (36 bytes per pair). The decoders return the number of
 * frames they completed: the whole request, or less when a frame carries the end flag, in which case the histories are left as they were
 * (the key has advanced past the frames read). */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>


#define ADX_FRAME_BYTES 18
#define ADX_FRAME_SAMPLES 32

typedef struct {
    int32_t y1, y2; /* the last two samples of the channel, newest first */
} AdxHist;

static int32_t sat16(int32_t v)
{
    return v > 32767 ? 32767 : v < -32768 ? -32768 : v;
}

/* The scale of the frame at `f`, or 0 for the end-of-stream frame; steps the key. */
static int32_t frame_scale(const uint8_t *f, int16_t *key, int32_t smul, int32_t sadd)
{
    int32_t word = (int16_t)(f[0] << 8 | f[1]);
    int32_t k;

    if (word & 0x8000)
        return 0;
    k = *key;
    *key = (int16_t)((sadd + k * smul) & 0x7fff);
    return ((word ^ k) & 0x1fff) + 1;
}

/* The next sample of a channel from its signed nibble. */
static int32_t next_sample(AdxHist *h, int32_t nibble, int32_t scale, int32_t c1, int32_t c2)
{
    int32_t y = sat16(nibble * scale + ((c1 * h->y1 + c2 * h->y2) >> 12));

    h->y2 = h->y1;
    h->y1 = y;
    return y;
}

static int32_t hi_nibble(uint8_t b)
{
    return (int8_t)b >> 4;
}

static int32_t lo_nibble(uint8_t b)
{
    return ((int32_t)(b & 15) ^ 8) - 8;
}

static void load_hist(AdxHist *h, const int16_t *hist)
{
    h->y1 = hist[0];
    h->y2 = hist[1];
}

static void store_hist(const AdxHist *h, int16_t *hist)
{
    hist[0] = (int16_t)h->y1;
    hist[1] = (int16_t)h->y2;
}

/* nfrm frames of one channel into out[nfrm * 32]. */
static int32_t decode_mono(const uint8_t *src, int32_t nfrm, int16_t *out, int16_t *hist, int32_t c1, int32_t c2, int16_t *key, int32_t smul,
                           int32_t sadd)
{
    AdxHist h;
    int32_t i, j;

    load_hist(&h, hist);
    for (i = 0; i < nfrm; i++, src += ADX_FRAME_BYTES) {
        int32_t scale = frame_scale(src, key, smul, sadd);

        if (scale == 0)
            return i;
        for (j = 0; j < 16; j++, out += 2) {
            out[0] = (int16_t)next_sample(&h, hi_nibble(src[2 + j]), scale, c1, c2);
            out[1] = (int16_t)next_sample(&h, lo_nibble(src[2 + j]), scale, c1, c2);
        }
    }
    store_hist(&h, hist);
    return nfrm;
}

/* nfrm frames of an interleaved stereo stream (nfrm / 2 pairs) into outl and outr[nfrm / 2 * 32]; with `mix` both outputs get
 * 0.7 * (left + right) (the game's mono option). */
static int32_t decode_stereo(const uint8_t *src, int32_t nfrm, int16_t *outl, int16_t *histl, int16_t *outr, int16_t *histr, int32_t c1,
                             int32_t c2, int16_t *key, int32_t smul, int32_t sadd, int mix)
{
    AdxHist hl, hr;
    int32_t i, j;

    load_hist(&hl, histl);
    load_hist(&hr, histr);
    for (i = 0; i < nfrm / 2; i++, src += 2 * ADX_FRAME_BYTES) {
        int32_t scale_l = frame_scale(src, key, smul, sadd);
        int32_t scale_r;
        const uint8_t *l = src + 2, *r = src + ADX_FRAME_BYTES + 2;

        if (scale_l == 0)
            return i * 2;
        scale_r = frame_scale(src + ADX_FRAME_BYTES, key, smul, sadd);
        if (scale_r == 0)
            return i * 2;
        for (j = 0; j < 16; j++, outl += 2, outr += 2) {
            int32_t l0 = next_sample(&hl, hi_nibble(l[j]), scale_l, c1, c2);
            int32_t r0 = next_sample(&hr, hi_nibble(r[j]), scale_r, c1, c2);
            int32_t l1 = next_sample(&hl, lo_nibble(l[j]), scale_l, c1, c2);
            int32_t r1 = next_sample(&hr, lo_nibble(r[j]), scale_r, c1, c2);

            if (mix) {
                outl[0] = outr[0] = (int16_t)sat16((l0 + r0) * 7 / 10);
                outl[1] = outr[1] = (int16_t)sat16((l1 + r1) * 7 / 10);
            } else {
                outl[0] = (int16_t)l0;
                outl[1] = (int16_t)l1;
                outr[0] = (int16_t)r0;
                outr[1] = (int16_t)r1;
            }
        }
    }
    store_hist(&hl, histl);
    store_hist(&hr, histr);
    return nfrm;
}

/* The retail decoders take c1, c2, smul and sadd as 16-bit values: their prologues sign-extend the low half of the register. */
#define NARROW(v) ((int32_t)(int16_t)(v))

/* 0x0053a410: ADX_DecodeMono4(src, nfrm, out, hist, c1, c2, &key, smul, sadd) */
int32_t func_0053a410(void *src, int32_t nfrm, void *out, void *hist, int32_t c1, int32_t c2, void *key, int32_t smul, int32_t sadd)
{
    return decode_mono(src, nfrm, out, hist, NARROW(c1), NARROW(c2), key, NARROW(smul), NARROW(sadd));
}

/* 0x0053a9b8: ADX_DecodeSte4AsSte(src, nfrm, outl, histl, outr, histr, c1, c2, &key, smul, sadd) */
int32_t func_0053a9b8(void *src, int32_t nfrm, void *outl, void *histl, void *outr, void *histr, int32_t c1, int32_t c2, void *key, int32_t smul,
                     int32_t sadd)
{
    return decode_stereo(src, nfrm, outl, histl, outr, histr, NARROW(c1), NARROW(c2), key, NARROW(smul), NARROW(sadd), 0);
}

/* 0x0053a5f0: ADX_DecodeSte4AsMono, the same with both outputs the mix */
int32_t func_0053a5f0(void *src, int32_t nfrm, void *outl, void *histl, void *outr, void *histr, int32_t c1, int32_t c2, void *key, int32_t smul,
                     int32_t sadd)
{
    return decode_stereo(src, nfrm, outl, histl, outr, histr, NARROW(c1), NARROW(c2), key, NARROW(smul), NARROW(sadd), 1);
}
