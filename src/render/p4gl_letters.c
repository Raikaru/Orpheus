/* include/p4pc/letters.h: the host's half. The disc's archive is read once, the letters are cut into one sheet, the sheet is a texture of the renderer. After a lost GL
 * context the texture is gone and the next letter asked for makes it again. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../platform/files/vfs.h"
#include "p4gl.h"
#include "p4gl_letters_core.h"
#include "p4pc/guest.h"
#include "p4pc/letters.h"
#include "p4pc/tmx.h"

#define SHEET_W 512
#define SHEET_H 256
#define TEXTURES 17 /* more than the set has */

/* Where each letter stands on the disc: the word's picture, the run of ink in it, and for letters that touch their neighbour the columns of the run. */
static const struct Where { char ch; uint8_t frame, run, from, to; } kWhere[] = {
    {'V', 144, 0, 0, 0}, {'I', 144, 1, 0, 0}, {'B', 144, 2, 0, 0}, {'O', 144, 5, 0, 0}, {'N', 144, 6, 0, 0}, {'C', 145, 3, 0, 0}, {'E', 145, 4, 0, 0},
    {'U', 147, 1, 0, 0}, {'S', 147, 3, 0, 0}, {'M', 147, 6, 0, 0}, {'T', 148, 0, 0, 0}, {'A', 151, 1, 0, 0}, {'F', 152, 3, 0, 0}, {'R', 152, 5, 0, 0},
    {'G', 4, 4, 0, 0}, {'K', 5, 1, 0, 0}, {'L', 0, 1, 0, 0}, {'P', 2, 7, 0, 0}, {'Q', 1, 0, 0, 0}, {'D', 146, 5, 0, 18}, {'Y', 147, 10, 17, 36}, {'H', 27, 0, 0, 0},
    {'0', 124, 0, 0, 0}, {'1', 125, 0, 0, 0}, {'2', 126, 0, 0, 0}, {'3', 127, 0, 0, 0}, {'4', 128, 0, 0, 0}, {'5', 129, 0, 0, 0}, {'6', 130, 0, 0, 0},
    {'7', 131, 0, 0, 0}, {'8', 132, 0, 0, 0}, {'9', 133, 0, 0, 0},
};

typedef struct Letter { short x, y, w, h; float wide; } Letter; /* in the sheet; wide: width for a height of 1 */
static Letter sLetter[128];
static P4RwRaster sRaster;
static int sState; /* 0 not made, 1, -1 */

static uint8_t *read_file(const char *path, size_t *size)
{
    uint8_t *data = NULL;
    long long n;
    const int fd = vfs_open(path, 0);

    if (fd < 0) return NULL;
    n = vfs_seek(fd, 0, SEEK_END);
    if (n > 0 && n < 16 * 1024 * 1024 && vfs_seek(fd, 0, SEEK_SET) == 0 && (data = malloc((size_t)n)) != NULL && vfs_read(fd, data, (int)n) != (int)n) {
        free(data);
        data = NULL;
    }
    vfs_close(fd);
    *size = data != NULL ? (size_t)n : 0;
    return data;
}

/* a letter `w` x `h` whose coverage is at `from` (one byte in `step` of a row `stride` long) into the sheet, white */
static void put(uint8_t *sheet, int penX, int penY, int w, int h, const uint8_t *from, int step, int stride)
{
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            uint8_t *o = sheet + ((penY + y) * SHEET_W + penX + x) * 4;
            o[3] = from[y * stride + x * step];
        }
}

static int make(void)
{
    const size_t bytes = (size_t)SHEET_W * SHEET_H * 4u;
    uint8_t *file = NULL, *sheet = calloc(1, bytes);
    P4TmxImage texture[TEXTURES];
    const uint8_t *spr = NULL;
    size_t size = 0, sprSize = 0;
    int textures = 0, frames = 0, penX = 1, penY = 1, ok = 0;

    memset(sLetter, 0, sizeof sLetter);
    memset(texture, 0, sizeof texture);
    if (sheet != NULL) file = read_file("DATA/CAMP/CAMP_SYS.PAK", &size);
    if (file != NULL && p4letters_member(file, size, "i_new_system01", &spr, &sprSize) && p4letters_spr_counts(spr, sprSize, &textures, &frames) && textures <= TEXTURES) {
        for (size_t i = 0; i < sizeof kWhere / sizeof kWhere[0]; i++) {
            const struct Where *at = &kWhere[i];
            P4LetterFrame f;
            P4LetterCut cut;
            P4TmxImage *t;
            int w, h;

            if (!p4letters_spr_frame(spr, sprSize, at->frame, &f)) continue;
            t = &texture[f.texture];
            if (t->rgba == NULL) {
                const uint8_t *tmx;
                size_t tmxSize;

                if (!p4letters_spr_texture(spr, sprSize, f.texture, &tmx, &tmxSize) || p4tmx_decode(tmx, tmxSize, t) != 0) continue;
            }
            if (f.right > (int)t->width || f.bottom > (int)t->height ||
                !p4letters_cut(t->rgba, (int)t->width, f.left, f.top, f.right, f.bottom, at->run, &cut)) continue;
            if (at->to != 0) {
                cut.x1 = cut.x0 + at->to < cut.x1 ? cut.x0 + at->to : cut.x1;
                cut.x0 += at->from;
            }
            w = cut.x1 - cut.x0;
            h = cut.y1 - cut.y0;
            /* a translated disc has other words there: a run far from a letter's shape is no letter */
            if (w < h / 8 || w > h * 2 || h < 8 || h > 60) continue;
            if (penX + w + 2 > SHEET_W) penX = 1, penY += 64;
            if (penY + h + 2 > SHEET_H) break;
            put(sheet, penX, penY, w, h, t->rgba + ((size_t)cut.y0 * t->width + (size_t)cut.x0) * 4u + 3u, 4, (int)t->width * 4);
            sLetter[(int)at->ch] = (Letter){(short)penX, (short)penY, (short)w, (short)h, (float)w / (float)h * (at->ch == 'H' ? 0.86f : 1.0f)};
            penX += w + 2;
            ok = 1;
        }
        for (int ch = 33; ok && ch < 127; ch++) {
            static uint8_t cell[64 * 48];
            int w;

            if (sLetter[ch].w != 0) continue;
            memset(cell, 0, sizeof cell);
            w = p4letters_own(ch, cell, 64);
            if (w <= 0) continue;
            if (penX + w + 2 > SHEET_W) penX = 1, penY += 64;
            if (penY + 50 > SHEET_H) break;
            put(sheet, penX, penY, w, 48, cell, 1, 64);
            sLetter[ch] = (Letter){(short)penX, (short)penY, (short)w, 40, (float)w / 40.0f};
            penX += w + 2;
        }
        for (size_t i = 0; i < (size_t)SHEET_W * SHEET_H; i++) sheet[i * 4] = sheet[i * 4 + 1] = sheet[i * 4 + 2] = 255; /* white everywhere: no dark rim where an edge is blended */
        ok = ok && p4gl_raster_host_picture(&sRaster, sheet, SHEET_W, SHEET_H) == 0;
    }
    for (int i = 0; i < TEXTURES; i++) p4tmx_free(&texture[i]);
    free(file);
    free(sheet);
    if (!ok) fprintf(stderr, "p4pc: letters: the disc's CONFIG words are not there: the game's font is used\n");
    return ok;
}

int p4letters_get(int ch, P4Letter *out)
{
    const Letter *l;
    float k;

    if (ch >= 'a' && ch <= 'z') ch -= 'a' - 'A';
    if (ch < 33 || ch > 126) return 0;
    if (sState > 0 && p4gl_raster_texture(&sRaster) == 0) sState = 0; /* a new GL context */
    if (sState == 0) sState = make() ? 1 : -1;
    if (sState < 0) return 0;
    l = &sLetter[ch];
    if (l->w == 0) return 0;
    out->raster = P4_H2G(&sRaster);
    out->u0 = (float)l->x / SHEET_W;
    out->u1 = (float)(l->x + l->w) / SHEET_W;
    out->v0 = (float)l->y / SHEET_H;
    out->v1 = (float)(l->y + l->h) / SHEET_H;
    if (l->h >= 16 && l->h <= 19 && ch != 'H') { /* cut from the page's own words: at their own pixels */
        out->w = (float)l->w;
        out->h = (float)l->h;
    } else {
        out->w = l->wide * P4LETTERS_HEIGHT;
        out->h = P4LETTERS_HEIGHT;
    }
    out->advance = out->w + 1.0f;
    if (ch == ',') { /* its tail hangs below the line */
        out->v1 = (float)(l->y + 48) / SHEET_H;
        out->h = P4LETTERS_HEIGHT * 1.2f;
    }
    return 1;
}

float p4letters_width(const char *text)
{
    float width = 0.0f;

    for (; *text != '\0'; text++) {
        P4Letter l;

        if (*text == ' ') width += P4LETTERS_SPACE;
        else if (!p4letters_get((unsigned char)*text, &l)) return -1.0f;
        else width += l.advance;
    }
    return width;
}
