/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: binary chunk streams (docs/rw_clean.md, plcore-stream).
 *
 * A chunk is three words (type, length, library stamp) and `length` bytes of body. The library stamp packs the version and
 * build of the library that wrote it. These functions read and write the words through the stream's own read, write and skip. */
#include "rwc.h"

typedef struct RwcChunkHeaderInfo {
    RwUInt32 type, length, version, buildNum;
    RwBool isComplex;
} RwcChunkHeaderInfo;

_Static_assert(sizeof(RwcChunkHeaderInfo) == 0x14, "a chunk header info is 0x14 bytes");

RwUInt32 RwStreamRead(void *stream, void *buffer, RwUInt32 length);
void *RwStreamWrite(void *stream, const void *buffer, RwUInt32 length);
void *RwStreamSkip(void *stream, RwUInt32 length);
void *memcpy(void *dst, const void *src, unsigned long count);

#define RWC_ERR_BADVERSION 0x80000004
#define RWC_ERR_READ 0x8000001A
#define RWC_VERSION_MIN 0x35000u
#define RWC_VERSION_END 0x37003u

/* The chunk types that hold other chunks: 5..11, 14, 15, 16, 18, 20 and 26. */
// FUN_003DED20
RwBool ChunkIsComplex(const RwcChunkHeaderInfo *info)
{
    RwUInt32 t = info->type;

    return (t >= 5 && t <= 11) || t == 14 || t == 15 || t == 16 || t == 18 || t == 20 || t == 26;
}

static void rwcUnpackStamp(RwUInt32 stamp, RwUInt32 *version, RwUInt32 *build)
{
    if (stamp & 0xFFFF0000u) {
        *version = ((stamp >> 14) & 0x3FF00u) + ((stamp >> 16) & 0x3Fu) + 0x30000u;
        *build = stamp & 0xFFFFu;
    } else {
        *version = stamp << 8;
        *build = 0;
    }
}

/* Reads a header; every out pointer is optional. */
// FUN_003DEEA0
RwBool RwStreamReadChunkHeader(void *stream, RwUInt32 *type, RwUInt32 *length, RwUInt32 *version, RwUInt32 *build)
{
    RwUInt32 words[3];
    RwUInt32 got;
    RwcChunkHeaderInfo info;

    got = RwStreamRead(stream, words, 12);
    if (got != 12) {
        rwcReportError(1, RWC_ERR_READ);
        return RWC_FALSE;
    }
    info.type = words[0];
    info.length = words[1];
    rwcUnpackStamp(words[2], &info.version, &info.buildNum);
    info.isComplex = ChunkIsComplex(&info);
    if (type) *type = info.type;
    if (length) *length = info.length;
    if (version) *version = info.version;
    if (build) *build = info.buildNum;
    return RWC_TRUE;
}

// FUN_003DEFF0
void *_rwStreamWriteVersionedChunkHeader(void *stream, RwUInt32 type, RwUInt32 size, RwUInt32 version, RwUInt32 build)
{
    RwUInt32 words[3];

    words[0] = type;
    words[1] = size;
    words[2] = (((version - 0x30000u) & 0x3FF00u) << 14) | ((version & 0x3Fu) << 16) | (build & 0xFFFFu);
    if (!RwStreamWrite(stream, words, 12))
        return 0;
    return stream;
}

// FUN_003DF050
RwBool RwStreamFindChunk(void *stream, RwUInt32 type, RwUInt32 *length, RwUInt32 *version)
{
    RwUInt32 t, len, ver;

    while (RwStreamReadChunkHeader(stream, &t, &len, &ver, 0)) {
        if (t == type) {
            if (ver < RWC_VERSION_MIN || ver >= RWC_VERSION_END) {
                rwcReportError(1, RWC_ERR_BADVERSION);
                return RWC_FALSE;
            }
            if (length) *length = len;
            if (version) *version = ver;
            return RWC_TRUE;
        }
        if (!RwStreamSkip(stream, len))
            return RWC_FALSE;
    }
    return RWC_FALSE;
}

// FUN_003DF1A0
void *RwStreamWriteReal(void *stream, const RwReal *reals, RwUInt32 size)
{
    RwReal copy[64];

    if (size == 0)
        return stream;
    if (size <= sizeof copy) {      /* the values go through a local copy (a place to convert in, on a program that stores them differently) */
        memcpy(copy, reals, size);
        reals = copy;
    }
    if (!RwStreamWrite(stream, reals, size))
        return 0;
    return stream;
}

// FUN_003DF240
void *RwStreamWriteInt32(void *stream, const void *values, RwUInt32 size)
{
    if (!RwStreamWrite(stream, values, size))
        return 0;
    return stream;
}

// FUN_003DF270
void *RwStreamWriteInt16(void *stream, const void *values, RwUInt32 size)
{
    if (!RwStreamWrite(stream, values, size))
        return 0;
    return stream;
}

// FUN_003DF2A0
void *RwStreamReadReal(void *stream, void *values, RwUInt32 size)
{
    if (!RwStreamRead(stream, values, size)) {
        rwcReportError(1, RWC_ERR_READ);
        return 0;
    }
    return stream;
}

// FUN_003DF300
void *RwStreamReadInt32(void *stream, void *values, RwUInt32 size)
{
    if (!RwStreamRead(stream, values, size)) {
        rwcReportError(1, RWC_ERR_READ);
        return 0;
    }
    return stream;
}

// FUN_003DF360
void *RwStreamReadInt16(void *stream, void *values, RwUInt32 size)
{
    if (!RwStreamRead(stream, values, size)) {
        rwcReportError(1, RWC_ERR_READ);
        return 0;
    }
    return stream;
}

// FUN_003DF3C0
void *RwStreamReadChunkHeaderInfo(void *stream, RwcChunkHeaderInfo *info)
{
    RwUInt32 words[3];

    if (RwStreamRead(stream, words, 12) != 12)
        return 0;
    info->type = words[0];
    info->length = words[1];
    rwcUnpackStamp(words[2], &info->version, &info->buildNum);
    info->isComplex = ChunkIsComplex(info);
    return stream;
}
