/* The player's copy of the boot executable, kept beside orpheus.ini (src/platform/config/p4iso.c extracts it from the disc image).
 *
 * The copy is keyed by its name (the profile's P4_GAME_ELF) and by the SHA-256 of its bytes, not by its size: two discs can hold boot files of the same
 * size (another revision, another region's build under one name, a patched executable) and a size check reused the first disc's file for the second. The disc's
 * executable is read at every start and hashed, the copy is hashed, and the copy is rewritten only when the two differ. No dependency on SDL or the settings
 * (tools/p3/tests/p4iso_cache_test.c links this file with iso9660.c and content_digest.c only). */
#ifndef P4PC_PLATFORM_CONFIG_P4ELF_CACHE_H
#define P4PC_PLATFORM_CONFIG_P4ELF_CACHE_H

#include <stddef.h>

#include "p4pc/content_digest.h"

#define P4ELF_CACHE_READ_ERROR (-1)  /* the executable could not be read from the disc image */
#define P4ELF_CACHE_WRITE_ERROR (-2) /* the copy could not be written */

/* Makes the file at `cache` hold the `size` bytes at byte `offset` of the disc image `iso` (p4iso_locate_elf gives both). Returns 0 with `digest` set to the
 * SHA-256 (lowercase hex) of those bytes, and *rewrote (when not NULL) set to 1 when the file was written and 0 when the copy there already had exactly those
 * bytes; or a P4ELF_CACHE_* error (the copy may then be absent or incomplete; the next start compares it again and rewrites it). */
int p4elf_cache_sync(const char *iso, long long offset, long long size, const char *cache, char digest[P4_CONTENT_DIGEST_HEX + 1], int *rewrote);

#endif
