/* SPDX-License-Identifier: LicenseRef-reconstructed */
/* The P3_NATIVE_ADX switch and the shadow bookkeeping of the native CRI audio (nadx.h, docs/p3/AUDIO-NATIVE.md). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "nadx.h"

#define NADX_DEFAULT_ON 1   /* a native subsystem is on unless P3_NATIVE_ADX says otherwise */

enum { SUB_DEC = P3N_DEC, SUB_SJ = P3N_SJ, SUB_STM = P3N_STM, SUB_ADXB = P3N_ADXB, SUB_ADXSJD = P3N_ADXSJD, SUB_ADXT = P3N_ADXT, SUB_ALL = P3N_DEC | P3N_SJ | P3N_STM | P3N_ADXB | P3N_ADXSJD | P3N_ADXT };

static struct {
    int init;
    unsigned native;   /* subsystems that run natively */
    unsigned shadow;   /* subsystems that run beside their translation */
} sw;

#define SHADOW_SLOTS 64
static struct {
    const char *what;
    unsigned long calls, bad;
} shadow_stat[SHADOW_SLOTS];

/* Per-function use counts (P3_NATIVE_ADX_LOG): open addressing over the retail addresses. */
#define HIT_SLOTS 1024
static struct {
    unsigned addr;
    unsigned long count;
} hits[HIT_SLOTS];
static int log_hits;

/* Path coverage (p3nat_cover). */
#define COVER_SLOTS 64
static struct {
    const char *what;
    unsigned long count;
} cover[COVER_SLOTS];

static unsigned sub_bit(const char *name, size_t len)
{
    static const struct { const char *name; unsigned bit; } tab[] = {
        { "dec", SUB_DEC }, { "adxb", SUB_ADXB }, { "adxsjd", SUB_ADXSJD }, { "sj", SUB_SJ }, { "stm", SUB_STM }, { "adxt", SUB_ADXT }, { "all", SUB_ALL },
    };
    unsigned i;

    for (i = 0; i < sizeof tab / sizeof tab[0]; i++)
        if (strlen(tab[i].name) == len && memcmp(tab[i].name, name, len) == 0)
            return tab[i].bit;
    return 0;
}

static unsigned parse_list(const char *s)
{
    unsigned m = 0;

    while (*s) {
        const char *e = strchr(s, ',');
        size_t n = e ? (size_t)(e - s) : strlen(s);
        unsigned b = sub_bit(s, n);

        if (b == 0 && n)
            fprintf(stderr, "p3nat: unknown subsystem '%.*s' in P3_NATIVE_ADX\n", (int)n, s);
        m |= b;
        s += n + (e != NULL);
    }
    return m;
}

static void report(void)
{
    int i;

    for (i = 0; i < SHADOW_SLOTS && shadow_stat[i].what; i++)
        fprintf(stderr, "p3nat: shadow %s: %lu calls, %lu mismatches\n", shadow_stat[i].what, shadow_stat[i].calls, shadow_stat[i].bad);
}

static void report_hits(void)
{
    int i, n = 0;

    for (i = 0; i < HIT_SLOTS; i++)
        if (hits[i].addr) {
            fprintf(stderr, "p3nat: native %08x: %lu calls\n", hits[i].addr, hits[i].count);
            n++;
        }
    fprintf(stderr, "p3nat: %d native functions ran\n", n);
    for (i = 0; i < COVER_SLOTS && cover[i].what; i++)
        fprintf(stderr, "p3nat: path %s: %lu uses\n", cover[i].what, cover[i].count);
}

static void count_hit(unsigned addr)
{
    unsigned i = (addr >> 2) * 2654435761u % HIT_SLOTS, probes;

    for (probes = 0; probes < HIT_SLOTS; probes++, i = (i + 1) % HIT_SLOTS) {
        if (hits[i].addr == addr || hits[i].addr == 0) {
            if (hits[i].addr == 0) {
                hits[i].addr = addr;
                fprintf(stderr, "p3nat: native %08x first call\n", addr);
            }
            hits[i].count++;
            return;
        }
    }
}

static void init(void)
{
    const char *e = getenv("P3_NATIVE_ADX");

    sw.init = 1;
    sw.native = NADX_DEFAULT_ON ? SUB_ALL : 0;
    if (e != NULL && *e != 0) {
        if (strcmp(e, "0") == 0 || strcmp(e, "off") == 0)
            sw.native = 0;
        else if (strcmp(e, "1") == 0 || strcmp(e, "on") == 0 || strcmp(e, "all") == 0)
            sw.native = SUB_ALL;
        else if (strcmp(e, "shadow") == 0)
            sw.native = 0, sw.shadow = SUB_ALL;
        else if (strncmp(e, "shadow:", 7) == 0)
            sw.native = 0, sw.shadow = parse_list(e + 7);
        else
            sw.native = parse_list(e);
    }
    if (sw.native || sw.shadow) {
        fprintf(stderr, "p3nat: P3_NATIVE_ADX=%s (native 0x%x, shadow 0x%x)\n", e ? e : "(default)", sw.native, sw.shadow);
        atexit(report);
        if (getenv("P3_NATIVE_ADX_LOG") != NULL) {
            log_hits = 1;
            atexit(report_hits);
        }
    }
}

/* P3_NATIVE_ADX_SKIP=<hex addr>,...: these functions run their translation although their subsystem is native (bisecting a divergence). */
static unsigned skip_addr[16];
static int skip_n, skip_read;

static int skipped(unsigned addr)
{
    int i;

    if (!skip_read) {
        const char *e = getenv("P3_NATIVE_ADX_SKIP");

        skip_read = 1;
        while (e && *e && skip_n < 16) {
            char *end;
            unsigned long v = strtoul(e, &end, 16);

            if (end == e)
                break;
            skip_addr[skip_n++] = (unsigned)v;
            e = *end == ',' ? end + 1 : end;
            if (*end != ',')
                break;
        }
    }
    for (i = 0; i < skip_n; i++)
        if (skip_addr[i] == addr)
            return 1;
    return 0;
}

int p3nat_on(unsigned subsystem, unsigned addr)
{
    if (!sw.init)
        init();
    if (skipped(addr))
        return 0;
    if ((sw.native | sw.shadow) & subsystem) {
        if (log_hits)
            count_hit(addr);
        return 1;
    }
    return 0;
}

int p3nat_shadow(unsigned subsystem)
{
    if (!sw.init)
        init();
    return (sw.shadow & subsystem) != 0;
}

void p3nat_cover(const char *what)
{
    int i;

    if (!sw.init)
        init();
    if (!log_hits)
        return;
    for (i = 0; i < COVER_SLOTS && cover[i].what && strcmp(cover[i].what, what) != 0; i++)
        ;
    if (i == COVER_SLOTS)
        return;
    if (!cover[i].what) {
        cover[i].what = what;
        fprintf(stderr, "p3nat: path %s first used\n", what);
    }
    cover[i].count++;
}

void p3nat_shadow_result(const char *what, int mismatch, const char *detail)
{
    int i;

    for (i = 0; i < SHADOW_SLOTS && shadow_stat[i].what && strcmp(shadow_stat[i].what, what) != 0; i++)
        ;
    if (i == SHADOW_SLOTS)
        return;
    shadow_stat[i].what = what;
    shadow_stat[i].calls++;
    if ((shadow_stat[i].calls & (shadow_stat[i].calls - 1)) == 0)   /* the run is usually killed, not ended: a line at every power of two */
        fprintf(stderr, "p3nat: shadow %s: %lu calls, %lu mismatches\n", what, shadow_stat[i].calls, shadow_stat[i].bad + (mismatch != 0));
    if (mismatch) {
        if (++shadow_stat[i].bad <= 8)
            fprintf(stderr, "p3nat: shadow %s mismatch #%lu (call %lu): %s\n", what, shadow_stat[i].bad, shadow_stat[i].calls, detail ? detail : "");
    }
}
