/* See p4elf_cache.h. */
#include "p4elf_cache.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "p4pc/hostpath.h"

/* The disc is larger than 2 GB and the executable is near its end. */
static int seek64(FILE *f, long long off)
{
#ifdef _WIN32
    return _fseeki64(f, off, SEEK_SET);
#else
    return fseeko(f, (off_t)off, SEEK_SET);
#endif
}

/* True when the file at `path` has exactly `size` bytes and their SHA-256 is `digest`. */
static int copy_matches(const char *path, long long size, const char *digest)
{
    unsigned char chunk[16384];
    char have[P4_CONTENT_DIGEST_HEX + 1];
    P4ContentDigest state;
    long long left = size;
    FILE *f = p4_host_fopen(path, "rb");

    if (f == NULL) {
        return 0;
    }
    p4_content_digest_begin(&state);
    while (left > 0) {
        size_t want = left < (long long)sizeof chunk ? (size_t)left : sizeof chunk;

        if (fread(chunk, 1, want, f) != want) {
            fclose(f);
            return 0; /* shorter than the disc's file */
        }
        p4_content_digest_update(&state, chunk, want);
        left -= (long long)want;
    }
    if (fgetc(f) != EOF) {
        fclose(f);
        return 0; /* longer than the disc's file */
    }
    fclose(f);
    p4_content_digest_end(&state, have);
    return strcmp(have, digest) == 0;
}

int p4elf_cache_sync(const char *iso, long long offset, long long size, const char *cache, char digest[P4_CONTENT_DIGEST_HEX + 1], int *rewrote)
{
    FILE *in, *out;
    char *buf;

    if (rewrote != NULL) {
        *rewrote = 0;
    }
    in = p4_host_fopen(iso, "rb");
    buf = size > 0 ? malloc((size_t)size) : NULL;
    if (in == NULL || buf == NULL || seek64(in, offset) != 0 || fread(buf, 1, (size_t)size, in) != (size_t)size) {
        if (in != NULL) {
            fclose(in);
        }
        free(buf);
        return P4ELF_CACHE_READ_ERROR;
    }
    fclose(in);
    p4_content_digest(buf, (size_t)size, digest);
    if (copy_matches(cache, size, digest)) {
        free(buf);
        return 0; /* the copy of this disc's executable, as before */
    }
    out = p4_host_fopen(cache, "wb");
    if (out == NULL || fwrite(buf, 1, (size_t)size, out) != (size_t)size) {
        if (out != NULL) {
            fclose(out);
        }
        free(buf);
        return P4ELF_CACHE_WRITE_ERROR;
    }
    if (fclose(out) != 0) {
        free(buf);
        return P4ELF_CACHE_WRITE_ERROR;
    }
    free(buf);
    if (rewrote != NULL) {
        *rewrote = 1;
    }
    return 0;
}
