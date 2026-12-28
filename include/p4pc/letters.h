/* The heavy capitals of the CONFIG and SYSTEM pages. They are cut, when first drawn, from the words of the player's own disc (DATA/CAMP/CAMP_SYS.PAK, i_new_system01:
 * VIBRATION, VOICE, ...) through the same file layer as the game, so a mod that replaces that picture changes these letters too; the few the words lack (J, W, X, Z and
 * some signs) are drawn by code in their weight. Presentation only: one texture of the renderer's, nothing in the game's memory.
 * Read by game-side units too: plain types only, addresses are guest addresses (p4pc/guest.h). */
#ifndef P4PC_LETTERS_H
#define P4PC_LETTERS_H

#include <stdint.h>

#define P4LETTERS_HEIGHT 17.0f /* a capital as the CONFIG page's own words stand on the 640 x 448 canvas */
#define P4LETTERS_SPACE 7.0f   /* a space at that height */

typedef struct P4Letter {
    uint32_t raster;        /* guest address of the RwRaster for rwRENDERSTATETEXTURERASTER */
    float u0, v0, u1, v1;
    float w, h;             /* the picture's size when capitals are P4LETTERS_HEIGHT tall */
    float advance;          /* the pen's step at that height */
} P4Letter;

/* 1: `ch` (a to z as capitals) is one of the letters; 0: it is not, or the disc has other words there (the caller then uses the game's font). */
int p4letters_get(int ch, P4Letter *out);
/* The width of `text` at P4LETTERS_HEIGHT; -1 when one of its characters has no letter. */
float p4letters_width(const char *text);

#endif
