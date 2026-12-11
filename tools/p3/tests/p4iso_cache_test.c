/* The player's copy of the boot executable (src/platform/config/p4elf_cache.c): keyed by name and SHA-256, not by size.
 *
 * Builds minimal ISO 9660 images in the working directory (a primary volume descriptor, a root directory, one file SLUS_216.21 whose bytes the test chooses),
 * walks them with the game's own walker (iso_walk, as p4iso_locate_elf does) and runs p4elf_cache_sync on them:
 *   - no copy yet: written; the same disc again: kept (not rewritten);
 *   - a second disc whose executable has the SAME size and other bytes (what a size-only key took for the first disc's file): rewritten, bytes are the second disc's;
 *   - a disc with a larger / smaller executable; a copy with one byte flipped, one byte short, one byte long: rewritten;
 *   - a disc image cut short inside the executable: read error, the copy is left as it was; a copy that cannot be created: write error.
 * Prints "p4iso_cache_test: ok (N checks)" and exits 0, or the failing lines and exits 1. Links p4elf_cache.c, iso9660.c, content_digest.c only (no SDL, no settings).
 * Run on a build host: tools/p3/tests/p4iso_cache.sh. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "iso9660.h"
#include "p4elf_cache.h"
#include "p4pc/content_digest.h"

#define ELF_NAME "SLUS_216.21"

static int checks, failures;

#define CHECK(c)                                                         \
    do {                                                                 \
        checks++;                                                        \
        if (!(c)) {                                                      \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); \
            failures++;                                                  \
        }                                                                \
    } while (0)

static void put32(unsigned char *p, unsigned v)
{
    p[0] = (unsigned char)v;
    p[1] = (unsigned char)(v >> 8);
    p[2] = (unsigned char)(v >> 16);
    p[3] = (unsigned char)(v >> 24);
    p[4] = (unsigned char)(v >> 24);
    p[5] = (unsigned char)(v >> 16);
    p[6] = (unsigned char)(v >> 8);
    p[7] = (unsigned char)v;
}

/* A directory record with a one-character name (0 = ".", 1 = "..") or a file name. Returns its length. */
static unsigned dir_record(unsigned char *rec, unsigned extent, unsigned length, int is_dir, const char *name, unsigned dot)
{
    unsigned name_len = name != NULL ? (unsigned)strlen(name) : 1u, len = 33u + name_len;

    len += len & 1u;
    memset(rec, 0, len);
    rec[0] = (unsigned char)len;
    put32(rec + 2, extent);
    put32(rec + 10, length);
    rec[25] = is_dir ? 2 : 0;
    rec[32] = (unsigned char)name_len;
    if (name != NULL) {
        memcpy(rec + 33, name, name_len);
    } else {
        rec[33] = (unsigned char)dot;
    }
    return len;
}

/* Writes an ISO 9660 image: sectors 0-15 empty, PVD at 16, root directory at 18, the file at 20. `cut` bytes are dropped from the end (an image cut short). */
static int make_iso(const char *path, const unsigned char *elf, unsigned size, unsigned cut)
{
    unsigned char *img;
    unsigned total = (20u * 2048u) + size, pos = 0;
    FILE *f;
    int ok;

    img = calloc(total, 1);
    if (img == NULL) {
        return -1;
    }
    img[16 * 2048] = 1;
    memcpy(img + 16 * 2048 + 1, "CD001", 5);
    img[16 * 2048 + 6] = 1;
    dir_record(img + 16 * 2048 + 156, 18, 2048, 1, NULL, 0);
    pos += dir_record(img + 18 * 2048 + pos, 18, 2048, 1, NULL, 0);
    pos += dir_record(img + 18 * 2048 + pos, 18, 2048, 1, NULL, 1);
    dir_record(img + 18 * 2048 + pos, 20, size, 0, ELF_NAME ";1", 0);
    memcpy(img + 20 * 2048, elf, size);
    f = fopen(path, "wb");
    ok = f != NULL && fwrite(img, 1, total - cut, f) == total - cut;
    if (f != NULL) {
        ok = fclose(f) == 0 && ok;
    }
    free(img);
    return ok ? 0 : -1;
}

typedef struct {
    long long offset, size;
    int found;
} Find;

static void visit(void *ctx, const char *path, long long offset, long long size)
{
    Find *f = ctx;

    if (strcmp(path, ELF_NAME) == 0) {
        f->offset = offset;
        f->size = size;
        f->found = 1;
    }
}

/* What p4iso_locate_elf does: the executable's place in the image. */
static int locate(const char *iso, long long *offset, long long *size)
{
    Find f = {0, 0, 0};
    FILE *fp = fopen(iso, "rb");

    if (fp == NULL) {
        return -1;
    }
    if (iso_walk(fp, 0, visit, &f) != 0 || !f.found) {
        fclose(fp);
        return -1;
    }
    fclose(fp);
    *offset = f.offset;
    *size = f.size;
    return 0;
}

static unsigned char *slurp(const char *path, long *size)
{
    FILE *f = fopen(path, "rb");
    unsigned char *b;

    if (f == NULL) {
        return NULL;
    }
    fseek(f, 0, SEEK_END);
    *size = ftell(f);
    fseek(f, 0, SEEK_SET);
    b = malloc((size_t)*size + 1);
    if (b != NULL && fread(b, 1, (size_t)*size, f) != (size_t)*size) {
        free(b);
        b = NULL;
    }
    fclose(f);
    return b;
}

static int put_file(const char *path, const unsigned char *bytes, size_t n)
{
    FILE *f = fopen(path, "wb");
    int ok = f != NULL && fwrite(bytes, 1, n, f) == n;

    if (f != NULL) {
        ok = fclose(f) == 0 && ok;
    }
    return ok ? 0 : -1;
}

/* True when the file at `path` is exactly `bytes`. */
static int file_is(const char *path, const unsigned char *bytes, unsigned n)
{
    long got = 0;
    unsigned char *b = slurp(path, &got);
    int same = b != NULL && got == (long)n && memcmp(b, bytes, n) == 0;

    free(b);
    return same;
}

static void fill(unsigned char *b, unsigned n, unsigned seed)
{
    unsigned i, x = seed * 2654435761u + 12345u;

    for (i = 0; i < n; i++) {
        x = x * 1664525u + 1013904223u;
        b[i] = (unsigned char)(x >> 24);
    }
}

/* One sync of the disc `iso` into `cache`: the return value and *rewrote. */
static int sync_disc(const char *iso, const char *cache, int *rewrote, char digest[P4_CONTENT_DIGEST_HEX + 1])
{
    long long off, size;

    if (locate(iso, &off, &size) != 0) {
        return 99;
    }
    return p4elf_cache_sync(iso, off, size, cache, digest, rewrote);
}

/* With a disc image as the argument (the player's own, never part of the repository): the executable of that disc into a copy, twice, then with one byte of the copy flipped.
 * Prints the executable's size and SHA-256 (compare with `sha256sum` of the file cut out of the image) and what each step did. */
static int real_disc(const char *iso)
{
    char cache[64], digest[P4_CONTENT_DIGEST_HEX + 1], again[P4_CONTENT_DIGEST_HEX + 1];
    long long off, size;
    long got = 0;
    unsigned char *bytes;
    int rewrote;

    snprintf(cache, sizeof cache, "p4ec_%u_real.elf", (unsigned)(size_t)&checks & 0xffffu);
    remove(cache);
    CHECK(locate(iso, &off, &size) == 0);
    CHECK(p4elf_cache_sync(iso, off, size, cache, digest, &rewrote) == 0 && rewrote == 1);
    printf("p4iso_cache_test: %s: offset %lld size %lld sha256 %s: first start writes the copy\n", ELF_NAME, off, size, digest);
    CHECK(p4elf_cache_sync(iso, off, size, cache, again, &rewrote) == 0 && rewrote == 0 && strcmp(digest, again) == 0);
    printf("p4iso_cache_test: second start (same disc): copy kept, rewrote=%d\n", rewrote);
    bytes = slurp(cache, &got);
    CHECK(bytes != NULL && got == (long)size);
    if (bytes != NULL && got == (long)size) {
        char flipped[P4_CONTENT_DIGEST_HEX + 1];

        p4_content_digest(bytes, (size_t)got, again);
        CHECK(strcmp(again, digest) == 0); /* the copy on disk is the digest above */
        bytes[got / 2] ^= 0x01; /* the same size, one bit different: what a size key could not see */
        CHECK(put_file(cache, bytes, (size_t)got) == 0);
        p4_content_digest(bytes, (size_t)got, flipped);
        CHECK(strcmp(flipped, digest) != 0);
        CHECK(p4elf_cache_sync(iso, off, size, cache, again, &rewrote) == 0 && rewrote == 1 && strcmp(again, digest) == 0);
        free(bytes);
        bytes = slurp(cache, &got);
        CHECK(bytes != NULL && got == (long)size);
        if (bytes != NULL) {
            p4_content_digest(bytes, (size_t)got, flipped);
            CHECK(strcmp(flipped, digest) == 0); /* the file on disk is the disc's again */
        }
        printf("p4iso_cache_test: copy of the right size with one bit flipped: rewritten (rewrote=%d), the file is sha256 %s again\n", rewrote, flipped);
    }
    free(bytes);
    if (failures != 0) {
        fprintf(stderr, "p4iso_cache_test: %d of %d checks failed\n", failures, checks);
        return 1;
    }
    printf("p4iso_cache_test: real disc ok (%d checks)\n", checks);
    return 0;
}

int main(int argc, char **argv)
{
    enum { SIZE = 300007 };
    static unsigned char a[SIZE], b[SIZE], c[SIZE + 4096], d[SIZE - 1000], copy[SIZE + 1];
    char isoa[64], isob[64], isoc[64], isod[64], isocut[64], cache[64], nowhere[96], want[P4_CONTENT_DIGEST_HEX + 1], got[P4_CONTENT_DIGEST_HEX + 1];
    unsigned pid = (unsigned)(size_t)&checks & 0xffffu;
    int rc, rewrote;

    if (argc > 1) {
        return real_disc(argv[1]);
    }
    snprintf(isoa, sizeof isoa, "p4ec_%u_a.iso", pid);
    snprintf(isob, sizeof isob, "p4ec_%u_b.iso", pid);
    snprintf(isoc, sizeof isoc, "p4ec_%u_c.iso", pid);
    snprintf(isod, sizeof isod, "p4ec_%u_d.iso", pid);
    snprintf(isocut, sizeof isocut, "p4ec_%u_cut.iso", pid);
    snprintf(cache, sizeof cache, "p4ec_%u_cache.elf", pid);
    snprintf(nowhere, sizeof nowhere, "p4ec_%u_no_such_dir/%s", pid, ELF_NAME);
    fill(a, SIZE, 1);
    fill(b, SIZE, 2); /* the same size as a, other bytes */
    fill(c, SIZE + 4096, 3);
    fill(d, SIZE - 1000, 4);
    CHECK(memcmp(a, b, SIZE) != 0);
    CHECK(make_iso(isoa, a, SIZE, 0) == 0);
    CHECK(make_iso(isob, b, SIZE, 0) == 0);
    CHECK(make_iso(isoc, c, SIZE + 4096, 0) == 0);
    CHECK(make_iso(isod, d, SIZE - 1000, 0) == 0);
    CHECK(make_iso(isocut, a, SIZE, 5000) == 0);

    /* no copy yet: written, and the digest is the SHA-256 of the disc's executable */
    remove(cache);
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));
    p4_content_digest(a, SIZE, want);
    CHECK(strcmp(got, want) == 0);

    /* the same disc again: the copy is kept */
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 0 && file_is(cache, a, SIZE) && strcmp(got, want) == 0);

    /* another disc, same size, other bytes: the copy is replaced by this disc's (a key of the size alone kept a here) */
    rc = sync_disc(isob, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, b, SIZE));
    p4_content_digest(b, SIZE, want);
    CHECK(strcmp(got, want) == 0);
    rc = sync_disc(isob, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 0 && file_is(cache, b, SIZE));

    /* and back: the first disc again */
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));

    /* a disc with a larger, then a smaller executable */
    rc = sync_disc(isoc, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, c, SIZE + 4096));
    rc = sync_disc(isod, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, d, SIZE - 1000));

    /* a copy of the right size with one byte flipped; one byte short; one byte long: rewritten */
    memcpy(copy, a, SIZE);
    copy[SIZE / 2] ^= 0x40;
    CHECK(put_file(cache, copy, SIZE) == 0);
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));
    CHECK(put_file(cache, a, SIZE - 1) == 0);
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));
    memcpy(copy, a, SIZE);
    copy[SIZE] = 0;
    CHECK(put_file(cache, copy, SIZE + 1) == 0);
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));
    CHECK(put_file(cache, a, 0) == 0); /* an empty copy */
    rc = sync_disc(isoa, cache, &rewrote, got);
    CHECK(rc == 0 && rewrote == 1 && file_is(cache, a, SIZE));

    /* an image cut short inside the executable: a read error, and the copy stays as it was */
    {
        long long off, size;

        CHECK(locate(isocut, &off, &size) == 0 && size == SIZE);
        rc = p4elf_cache_sync(isocut, off, size, cache, got, &rewrote);
        CHECK(rc == P4ELF_CACHE_READ_ERROR && rewrote == 0 && file_is(cache, a, SIZE));
        rc = p4elf_cache_sync("p4ec_no_such_disc.iso", 0, 100, cache, got, &rewrote);
        CHECK(rc == P4ELF_CACHE_READ_ERROR && file_is(cache, a, SIZE));
    }

    /* a copy that cannot be created: a write error */
    rc = sync_disc(isoa, nowhere, &rewrote, got);
    CHECK(rc == P4ELF_CACHE_WRITE_ERROR && rewrote == 0);

    if (failures != 0) {
        fprintf(stderr, "p4iso_cache_test: %d of %d checks failed\n", failures, checks);
        return 1;
    }
    printf("p4iso_cache_test: ok (%d checks)\n", checks);
    return 0;
}
