/* The pure half of the CONFIG page's capitals (src/render/p4gl_letters_core.c) on records made here: the archive member, a sprite record's frame, the cut of one letter out of a
 * word, and the letters drawn by code. */
#include <stdio.h>
#include <string.h>

#include "p4gl_letters_core.h"

static int sFail;
#define CHECK(x) do { if (!(x)) { printf("letters_test: line %d: %s\n", __LINE__, #x); sFail = 1; } } while (0)

static void u32le(uint8_t *p, unsigned v) { p[0] = (uint8_t)v, p[1] = (uint8_t)(v >> 8), p[2] = (uint8_t)(v >> 16), p[3] = (uint8_t)(v >> 24); }

int main(void)
{
    static uint8_t file[1024], rgba[32 * 20 * 4], cell[64 * 48];
    uint8_t *spr = file + 256, *frame;
    const uint8_t *member = NULL, *tmx = NULL;
    size_t memberSize = 0, tmxSize = 0;
    P4LetterFrame f;
    P4LetterCut cut;
    int textures = 0, frames = 0, x, y;

    /* an archive of one member: its name, its size at 252, its bytes */
    strcpy((char *)file, "data/I_NEW_SYSTEM01.SPR");
    u32le(file + 252, 512);
    memcpy(spr + 8, "SPR0", 4);
    spr[0x14] = 1, spr[0x16] = 1;                       /* one texture, one frame */
    u32le(spr + 0x20 + 4, 0x100);                       /* the texture's place */
    u32le(spr + 0x28 + 4, 0x40);                        /* the frame's */
    frame = spr + 0x40;
    u32le(frame + 0x54, 1), u32le(frame + 0x58, 2), u32le(frame + 0x5c, 30), u32le(frame + 0x60, 19);
    CHECK(p4letters_member(file, sizeof file, "i_new_system01", &member, &memberSize) && member == spr && memberSize == 512);
    CHECK(!p4letters_member(file, sizeof file, "i_other", &member, &memberSize));
    CHECK(p4letters_spr_counts(spr, 512, &textures, &frames) && textures == 1 && frames == 1);
    CHECK(p4letters_spr_texture(spr, 512, 0, &tmx, &tmxSize) && tmx == spr + 0x100);
    CHECK(p4letters_spr_frame(spr, 512, 0, &f) && f.left == 1 && f.top == 2 && f.right == 30 && f.bottom == 19 && f.drawW == 29 && f.drawH == 17);
    CHECK(!p4letters_spr_frame(spr, 512, 1, &f));

    /* a word of two letters, columns 2..7 and 10..14, rows 3..16 */
    for (y = 3; y < 17; y++)
        for (x = 2; x < 15; x++)
            if (x < 8 || x >= 10) rgba[(y * 32 + x) * 4 + 3] = 255;
    CHECK(p4letters_cut(rgba, 32, 0, 0, 32, 20, 0, &cut) && cut.x0 == 2 && cut.x1 == 8 && cut.y0 == 3 && cut.y1 == 17);
    CHECK(p4letters_cut(rgba, 32, 0, 0, 32, 20, 1, &cut) && cut.x0 == 10 && cut.x1 == 15);
    CHECK(!p4letters_cut(rgba, 32, 0, 0, 32, 20, 2, &cut));

    /* the letters the words lack */
    for (const char *c = "JWXZ'():.,-+/!%"; *c != '\0'; c++) {
        int w, ink = 0;

        memset(cell, 0, sizeof cell);
        w = p4letters_own(*c, cell, 64);
        for (x = 0; x < 64 * 48; x++) ink += cell[x] > 127;
        CHECK(w > 0 && w <= 62 && ink > 20);
    }
    CHECK(p4letters_own('A', cell, 64) == 0);

    if (!sFail) printf("letters_test: ok\n");
    return sFail;
}
