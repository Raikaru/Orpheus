/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: reading a matrix from a binary stream (docs/rw_clean.md, math-stream).
 *
 * Only Persona 3 links this function (its program has it at 0x004C19F0; Persona 4's does not), so the marker is the per-game
 * `FUN_P3_` form (tools/rw_clean_bind.py). Written from the facts recorded about that function: a matrix chunk is a struct chunk
 * holding 0x34 bytes (right, up, at, position, type), its version must lie in [0x35000, 0x37003), a type word of 3 (orthonormal)
 * is normalised on load. The stream, matrix-creation and orthonormalisation entry points are the program's own. */
#include <stddef.h>
#include "rwc.h"

typedef struct RwcStreamMatrix {
    RwV3d right, up, at, pos;
    RwUInt32 type;
} RwcStreamMatrix;

_Static_assert(sizeof(RwcStreamMatrix) == 0x34, "a stored matrix is 0x34 bytes");

#define RWC_ID_STRUCT 1
#define RWC_VERSION_MIN 0x35000u
#define RWC_VERSION_END 0x37003u
#define RWC_ERR_BADVERSION 0x80000004
#define RWC_ERR_READ 0x8000001A

RwBool RwStreamFindChunk(void *stream, RwUInt32 type, RwUInt32 *length, RwUInt32 *version);
RwUInt32 RwStreamRead(void *stream, void *buffer, RwUInt32 length);
RwMatrix *RwMatrixCreate(void);
RwMatrix *RwMatrixOrthoNormalize(RwMatrix *dst, const RwMatrix *src);
/* The retail memset (include/p4pc/libc_rename.h binds the name to it). */
void *memset(void *dst, int value, size_t count);

// FUN_P3_004C19F0
RwMatrix *RwMatrixStreamRead(void *stream, RwMatrix *matrix)
{
    RwcStreamMatrix stored;
    RwUInt32 length;
    RwUInt32 version;

    if (!RwStreamFindChunk(stream, RWC_ID_STRUCT, &length, &version)) {
        rwcReportError(1, RWC_ERR_READ);
        return 0;
    }
    if (version < RWC_VERSION_MIN || version >= RWC_VERSION_END) {
        rwcReportError(1, RWC_ERR_BADVERSION);
        return 0;
    }
    memset(&stored, 0, sizeof stored);
    if (length > sizeof stored || RwStreamRead(stream, &stored, length) != length) {      /* a longer chunk would overrun the stored matrix: refused */
        rwcReportError(1, RWC_ERR_READ);
        return 0;
    }
    if (!matrix) {
        matrix = RwMatrixCreate();
        if (!matrix)
            return 0;
    }
    matrix->flags = 0;
    matrix->right = stored.right;
    matrix->up = stored.up;
    matrix->at = stored.at;
    matrix->pos = stored.pos;
    matrix->flags = stored.type & RWC_MATRIX_TYPEMASK;
    if ((stored.type & RWC_MATRIX_TYPEMASK) == RWC_MATRIX_ORTHONORMAL)
        RwMatrixOrthoNormalize(matrix, matrix);
    return matrix;
}
