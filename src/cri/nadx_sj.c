/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* Native stream-joint helpers (subsystem "sj", nadx.h): SJ_SplitChunk and the joints' error report. */
#include <stdint.h>
#include <stdio.h>

#include "cri_mem.h"
#include "nadx.h"

extern int32_t func_005617f0(const char *text);   /* the SJ error callback with the finished message */

/* SJ_SplitChunk(src, nbyte, a, b): cut a chunk in two: a gets the first nbyte bytes (all of them when the chunk is shorter), b the rest (an
 * empty chunk has no data pointer). src may be a or b. */
int32_t func_00563c28(void *src, int32_t nbyte, void *a_, void *b_)
{
    Ck whole = *(Ck *)src, *a = a_, *b = b_;
    int32_t rest;

    *a = whole;
    if (nbyte < a->len)
        a->len = nbyte;
    rest = whole.len - a->len;
    b->len = rest;
    b->data = rest != 0 ? a->data + (uint32_t)a->len : 0;
    return (int32_t)b->data;
}

/* The report both joint kinds make (SJMEM at 0x561828, SJRBF at 0x562240): the two strings are joined into one message for the error
 * callback. */
static int32_t report(const char *what, const char *why)
{
    char text[256];

    snprintf(text, sizeof text, "%s%s", what, why);
    return func_005617f0(text);
}

int32_t func_00561828(const char *what, const char *why)
{
    return report(what, why);
}

int32_t func_00562240(const char *what, const char *why)
{
    return report(what, why);
}
