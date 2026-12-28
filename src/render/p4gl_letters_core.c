/* p4gl_letters_core.h: reading the disc's picture records from bytes, cutting letters out of the game's words, drawing the few letters the words lack. */
#include "p4gl_letters_core.h"

#include <string.h>

static uint32_t u32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static int s32v(const uint8_t *p) { return (int)u32(p); }
static int u16v(const uint8_t *p) { return p[0] | p[1] << 8; }
static int lower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }

static int is_record(const uint8_t *data, size_t size) { return size >= 0x20 && (memcmp(data + 8, "SPR0", 4) == 0 || memcmp(data + 8, "TMX0", 4) == 0); }

int p4letters_member(const uint8_t *data, size_t size, const char *prefix, const uint8_t **out, size_t *outSize)
{
    size_t at = 0;

    if (data == NULL) return 0;
    if (is_record(data, size)) {
        *out = data;
        *outSize = size;
        return 1;
    }
    /* 252 bytes of name, the size, the bytes, and the next one on a multiple of 64 */
    while (at + 256 <= size && data[at] != 0) {
        const uint8_t *name = data + at;
        const size_t bytes = u32(data + at + 252);
        size_t base = 0, i;

        if (bytes > size - at - 256) return 0;
        for (i = 0; i < 252 && name[i] != 0; i++)
            if (name[i] == '/' || name[i] == '\\') base = i + 1;
        for (i = 0; prefix[i] != 0 && base + i < 252 && lower(name[base + i]) == lower((unsigned char)prefix[i]); i++) {}
        if (prefix[i] == 0) {
            *out = data + at + 256;
            *outSize = bytes;
            return 1;
        }
        at = (at + 256 + bytes + 63) & ~(size_t)63;
    }
    return 0;
}

int p4letters_spr_counts(const uint8_t *spr, size_t size, int *textures, int *frames)
{
    if (size < 0x20 || memcmp(spr + 8, "SPR0", 4) != 0) return 0;
    *textures = u16v(spr + 0x14);
    *frames = u16v(spr + 0x16);
    return (size_t)0x20 + 8u * ((size_t)*textures + (size_t)*frames) <= size;
}

int p4letters_spr_texture(const uint8_t *spr, size_t size, int index, const uint8_t **tmx, size_t *tmxSize)
{
    int nt, nf;
    size_t at;

    if (!p4letters_spr_counts(spr, size, &nt, &nf) || index < 0 || index >= nt) return 0;
    at = u32(spr + 0x20 + index * 8 + 4);
    if (at >= size) return 0;
    *tmx = spr + at;
    *tmxSize = size - at;
    return 1;
}

int p4letters_spr_frame(const uint8_t *spr, size_t size, int index, P4LetterFrame *out)
{
    int nt, nf, k, c;
    size_t at;
    const uint8_t *r;

    if (!p4letters_spr_counts(spr, size, &nt, &nf) || index < 0 || index >= nf) return 0;
    at = u32(spr + 0x20 + (nt + index) * 8 + 4);
    if (at >= size || size - at < 0x78) return 0;
    r = spr + at;
    out->texture = s32v(r + 0x14);
    out->flags = u32(r + 0x18);
    out->x = s32v(r + 0x44);
    out->y = s32v(r + 0x48);
    out->left = s32v(r + 0x54);
    out->top = s32v(r + 0x58);
    out->right = s32v(r + 0x5c);
    out->bottom = s32v(r + 0x60);
    for (k = 0; k < 4; k++)
        for (c = 0; c < 4; c++) out->color[k][c] = r[0x64 + k * 4 + 3 - c];
    out->drawW = (int16_t)u16v(r + 0x74);
    out->drawH = (int16_t)u16v(r + 0x76);
    if (out->drawW <= 0) out->drawW = out->right - out->left;
    if (out->drawH <= 0) out->drawH = out->bottom - out->top;
    return out->texture >= 0 && out->texture < nt && out->right > out->left && out->bottom > out->top && out->left >= 0 && out->top >= 0;
}

enum { PSMCT32 = 0x00, PSMT8 = 0x13, PSMT4 = 0x14 };

/* A word of the disc is white ink on nothing: its rows with ink over 40 %, and the runs of columns over 25 %. */
int p4letters_cut(const uint8_t *rgba, int texW, int left, int top, int right, int bottom, int run, P4LetterCut *out)
{
    int x, y, n = -1, y0 = -1, y1 = -1, start = -1;

    for (y = top; y < bottom; y++)
        for (x = left; x < right; x++)
            if (rgba[(y * texW + x) * 4 + 3] > 102) {
                if (y0 < 0) y0 = y;
                y1 = y + 1;
                break;
            }
    if (y0 < 0) return 0;
    for (x = left; x <= right; x++) {
        int on = 0;

        for (y = y0; x < right && y < y1 && !on; y++) on = rgba[(y * texW + x) * 4 + 3] > 64;
        if (on && start < 0) {
            start = x;
            n++;
        } else if (!on && start >= 0) {
            if (n == run) {
                out->x0 = start;
                out->x1 = x;
                out->y0 = y0;
                out->y1 = y1;
                return 1;
            }
            start = -1;
        }
    }
    return 0;
}

/* ---- our own shapes ---- */
#define SUB 8 /* samples per pixel and axis */
typedef struct Pt { float x, y; } Pt;

static int inside(const Pt *p, int n, float x, float y)
{
    int i, j, in = 0;

    for (i = 0, j = n - 1; i < n; j = i++)
        if ((p[i].y > y) != (p[j].y > y) && x < (p[j].x - p[i].x) * (y - p[i].y) / (p[j].y - p[i].y) + p[i].x) in = !in;
    return in;
}

static float cover(const Pt *p, int n, int x, int y, float unit)
{
    int i, j, hit = 0;

    for (j = 0; j < SUB; j++)
        for (i = 0; i < SUB; i++) hit += inside(p, n, ((float)x + ((float)i + 0.5f) / SUB) * unit, ((float)y + ((float)j + 0.5f) / SUB) * unit);
    return (float)hit / (SUB * SUB);
}

/* The letters the CONFIG words lack, in their weight: bars and slants on a cell 40 tall. Each row: letter, width, then up to four quads. */
typedef struct Own { char ch; int w, n; Pt q[4][4]; } Own;
#define R(a, b, c, d) {{a, b}, {c, b}, {c, d}, {a, d}}
static const Own kOwn[] = {
    {'J', 33, 3, {R(21, 0, 33, 30), R(0, 24, 11, 30), {{0, 28}, {33, 28}, {25, 40}, {8, 40}}}},
    {'W', 62, 4, {{{0, 0}, {12, 0}, {22, 40}, {11, 40}}, {{25, 0}, {37, 0}, {22, 40}, {11, 40}}, {{25, 0}, {37, 0}, {51, 40}, {40, 40}}, {{50, 0}, {62, 0}, {51, 40}, {40, 40}}}},
    {'X', 44, 2, {{{0, 0}, {14, 0}, {44, 40}, {30, 40}}, {{30, 0}, {44, 0}, {14, 40}, {0, 40}}}},
    {'Z', 38, 3, {R(1, 0, 37, 9), R(0, 31, 38, 40), {{23, 9}, {37, 9}, {15, 31}, {0, 31}}}},
    {'-', 20, 1, {R(2, 17, 18, 26)}},
    {':', 12, 2, {R(1, 10, 11, 19), R(1, 30, 11, 40)}},
    {'.', 12, 1, {R(1, 30, 11, 40)}},
    {',', 12, 2, {R(1, 30, 11, 40), {{5, 40}, {11, 40}, {6, 47}, {2, 47}}}},
    {'/', 24, 1, {{{16, 0}, {24, 0}, {8, 40}, {0, 40}}}},
    {'\'', 10, 1, {{{1, 0}, {10, 0}, {7, 13}, {2, 13}}}},
    {'+', 30, 2, {R(11, 6, 19, 34), R(1, 16, 29, 24)}},
    {'%', 40, 3, {R(1, 1, 13, 15), R(27, 25, 39, 39), {{27, 0}, {35, 0}, {13, 40}, {5, 40}}}},
    {'!', 13, 2, {{{1, 0}, {12, 0}, {10, 26}, {3, 26}}, R(1, 30, 12, 40)}},
    {'(', 17, 3, {{{9, 0}, {17, 0}, {9, 12}, {1, 12}}, R(1, 12, 9, 28), {{1, 28}, {9, 28}, {17, 40}, {9, 40}}}},
    {')', 17, 3, {{{0, 0}, {8, 0}, {16, 12}, {8, 12}}, R(8, 12, 16, 28), {{8, 28}, {16, 28}, {8, 40}, {0, 40}}}},
};

int p4letters_own(int ch, uint8_t *alpha, int capW)
{
    size_t i;
    int x, y, k;

    for (i = 0; i < sizeof kOwn / sizeof kOwn[0]; i++) {
        if (kOwn[i].ch != ch) continue;
        if (kOwn[i].w > capW) return 0;
        for (y = 0; y < 48; y++)
            for (x = 0; x < kOwn[i].w; x++) {
                float v = 0;

                for (k = 0; k < kOwn[i].n; k++) {
                    const float c = cover(kOwn[i].q[k], 4, x, y, 1.0f);
                    v = v + c - v * c;
                }
                alpha[y * capW + x] = (uint8_t)(v * 255.0f + .5f);
            }
        return kOwn[i].w;
    }
    return 0;
}
