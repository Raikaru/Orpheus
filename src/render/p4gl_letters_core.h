/* p4gl_letters_core.c: the pure half of the heavy capitals (include/p4pc/letters.h): reads the disc's archives and SPR0 records from bytes, cuts a letter out of one of
 * the game's words, and draws the letters the words lack. No GL, no files: tools/p3/tests/letters_test.c tests it with records made by the test. */
#ifndef P4GL_LETTERS_CORE_H
#define P4GL_LETTERS_CORE_H

#include <stddef.h>
#include <stdint.h>

/* The member whose file name (without folders, any case) begins with `prefix`; the file itself when it is no archive. 1 / 0. */
int p4letters_member(const uint8_t *data, size_t size, const char *prefix, const uint8_t **out, size_t *outSize);

typedef struct P4LetterFrame {
    int texture;                /* index into the record's textures */
    unsigned flags;             /* 1: mirrored left/right, 2: up/down */
    int x, y;
    int left, top, right, bottom; /* texels */
    int drawW, drawH;           /* the size it is drawn at */
    uint8_t color[4][4];        /* RGBA per corner in the record's order (top left, top right, bottom left, bottom right); 0x80 = 1 */
} P4LetterFrame;

int p4letters_spr_counts(const uint8_t *spr, size_t size, int *textures, int *frames);
int p4letters_spr_texture(const uint8_t *spr, size_t size, int index, const uint8_t **tmx, size_t *tmxSize);
int p4letters_spr_frame(const uint8_t *spr, size_t size, int index, P4LetterFrame *out);

/* One letter in a word picture: the `run`-th run of columns with ink. x0..x1 = the letter, y0..y1 = the word's rows with ink. */
typedef struct P4LetterCut { int x0, x1, y0, y1; } P4LetterCut;
int p4letters_cut(const uint8_t *rgba, int texW, int left, int top, int right, int bottom, int run, P4LetterCut *out);

/* Our own letters (J W X Z and signs): coverage 0..255 of a cell 40 tall, `capW` wide; returns the width, 0 when `ch` is none of them. */
int p4letters_own(int ch, uint8_t *alpha, int capW);

#endif
