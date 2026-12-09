/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the stream core (docs/rw_clean.md, plcore-bastream).
 *
 * A stream is a 0x24-byte record: type, access, a position word the program does not use, five words of per-type state
 * and an "allocated" flag. Types: 1 a file the caller opened (state: the file), 2 a file the stream opens by name, 3 a
 * block of memory (state: position, size, block) and 4 a set of caller callbacks (state: close, read, write, skip and a
 * data word). Access: 1 read, 2 write, 3 both. The file functions are the program's own (they reach the file system through
 * the table at word 0x50 of a file object). Records come from the stream module's free list. */
#define RWC_PLCORE 1
#include "rwc.h"

typedef struct RwcStreamMemory {
    RwUInt32 position;
    RwUInt32 size;
    RwUInt8 *block;
} RwcStreamMemory;

typedef struct RwcStreamCustom {
    RwBool (*close)(void *data);
    RwBool (*read)(void *data, void *buffer, RwUInt32 length);
    RwBool (*write)(void *data, const void *buffer, RwUInt32 length);
    RwBool (*skip)(void *data, RwUInt32 length);
    void *data;
} RwcStreamCustom;

typedef struct RwcStream {
    RwUInt32 type;
    RwUInt32 access;
    RwUInt32 unused;
    union {
        RwcStreamMemory memory;
        void *file;
        RwcStreamCustom custom;
    } u;
    RwBool allocated;
} RwcStream;

_Static_assert(sizeof(RwcStreamMemory) == 12, "memory state");
_Static_assert(sizeof(RwcStreamCustom) == 20, "custom state");
_Static_assert(sizeof(RwcStream) == 0x24, "a stream record is 0x24 bytes");

/* The memory a caller hands a memory read stream, and what a closed memory write stream reports. */
typedef struct RwcMemoryRegion {
    RwUInt8 *start;
    RwUInt32 length;
} RwcMemoryRegion;

typedef struct RwcStreamGlobals {
    void *freeList;
} RwcStreamGlobals;

#define RWC_STREAM RWC_MODULE_GLOBALS(RwcStreamGlobals, RWC_STREAM_MODULE)

#define RWC_STREAM_FILE 1
#define RWC_STREAM_FILENAME 2
#define RWC_STREAM_MEMORY 3
#define RWC_STREAM_CUSTOM 4

#define RWC_ACCESS_READ 1
#define RWC_ACCESS_WRITE 2
#define RWC_ACCESS_APPEND 3

#define RWC_STREAM_HINT 0x00030404u
#define RWC_STREAM_LIST_HINT 0x00040404u
#define RWC_MEMORY_GROW_HINT 0x01030404u
#define RWC_MEMORY_FIRST_HINT 0x00030404u
#define RWC_MEMORY_STEP 0x200u

#define RWC_ERR_ACCESS 0x0d
#define RWC_ERR_TYPE 0x0e
#define RWC_ERR_FILE 0x80000002
#define RWC_ERR_SHORT 5
#define RWC_ERR_READ 0x8000001A
#define RWC_ERR_WRITE 0x8000001C

void *RwFreeListCreateAndPreallocateSpace(RwInt32 entrySize, RwInt32 entriesPerBlock, RwInt32 alignment, RwInt32 numBlocksToPreallocate,
                                          void *inPlaceSpaceForFreeListStruct, RwUInt32 hint);
RwBool RwFreeListDestroy(void *freeList);
void *memcpy(void *dst, const void *src, unsigned long count);

/* The program's file functions (retail addresses 0x003dddf0 open by name, 0x003ddf20 close, 0x003ddf80 read, 0x003ddfd0 write,
 * 0x003de020 seek). */
void *func_003dddf0(const char *name, const char *mode);
RwInt32 RwFclose(void *file);
RwInt32 RwFeof(void *file);
RwUInt32 func_003ddf80(void *buffer, RwUInt32 size, RwUInt32 count, void *file);
RwUInt32 func_003ddfd0(const void *buffer, RwUInt32 size, RwUInt32 count, void *file);
RwInt32 func_003de020(void *file, RwInt32 offset, RwInt32 origin);

// FUN_003E2570
void *rwcStreamModuleOpen(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcStreamGlobals *g;

    (void)size;
    RWC_STREAM_MODULE.globalsOffset = offset;
    g = RWC_STREAM;
    g->freeList = RwFreeListCreateAndPreallocateSpace(sizeof(RwcStream), 16, 4, 1, RWC_STREAM_FREELIST_DESC, RWC_STREAM_LIST_HINT);
    if (!g->freeList)
        return 0;
    RWC_STREAM_MODULE.numInstances++;
    return instance;
}

// FUN_003E25F0
void *rwcStreamModuleClose(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcStreamGlobals *g = RWC_STREAM;

    (void)offset;
    (void)size;
    if (g->freeList) {
        RwFreeListDestroy(g->freeList);
        g->freeList = 0;
    }
    RWC_STREAM_MODULE.numInstances--;
    return instance;
}

// FUN_003E2650
RwcStream *StreamFileNameInitialize(RwcStream *stream, RwUInt32 access, const char *name)
{
    const char *mode;
    void *file;

    if (access == RWC_ACCESS_READ)
        mode = "rb";
    else if (access == RWC_ACCESS_WRITE)
        mode = "wb";
    else if (access == RWC_ACCESS_APPEND)
        mode = "ab";
    else {
        rwcReportError(1, RWC_ERR_ACCESS);
        return 0;
    }
    file = func_003dddf0(name, mode);
    if (!file) {      /* the record keeps what it held */
        rwcReportError(1, RWC_ERR_FILE);
        return 0;
    }
    stream->u.file = file;
    return stream;
}

// FUN_003E2750
RwcStream *StreamMemoryInitialize(RwcStream *stream, RwUInt32 access, const RwcMemoryRegion *region)
{
    if (access != RWC_ACCESS_READ && access != RWC_ACCESS_WRITE && access != RWC_ACCESS_APPEND) {
        rwcReportError(1, RWC_ERR_ACCESS);
        return 0;
    }
    stream->u.memory.position = 0;
    stream->u.memory.size = 0;
    stream->u.memory.block = 0;
    if (access & RWC_ACCESS_READ) {
        stream->u.memory.size = region->length;
        stream->u.memory.block = region->start;
    }
    if (access == RWC_ACCESS_APPEND)
        stream->u.memory.position = stream->u.memory.size;
    return stream;
}

// FUN_003E2800
RwcStream *_rwStreamInitialize(RwcStream *stream, RwBool allocated, RwUInt32 type, RwUInt32 access, const void *data)
{
    stream->type = type;
    stream->access = access;
    stream->allocated = allocated;
    switch (type) {
    case RWC_STREAM_FILE:
        stream->u.file = (void *)data;
        return stream;
    case RWC_STREAM_FILENAME:
        return StreamFileNameInitialize(stream, access, (const char *)data);
    case RWC_STREAM_MEMORY:
        return StreamMemoryInitialize(stream, access, (const RwcMemoryRegion *)data);
    case RWC_STREAM_CUSTOM:
        memcpy(&stream->u.custom, data, sizeof stream->u.custom);
        return stream;
    }
    rwcReportError(1, RWC_ERR_TYPE);
    return 0;
}

/* Makes room for `length` more bytes at the position of a memory write stream. */
static RwBool rwcMemoryReserve(RwcStreamMemory *m, RwUInt32 length)
{
    if (!m->block) {
        m->block = (RwUInt8 *)RWC_ALLOC_MALLOC(RWC_MEMORY_STEP, RWC_MEMORY_FIRST_HINT);
        if (!m->block)
            return RWC_FALSE;
        m->size = RWC_MEMORY_STEP;
    }
    if (m->position + length > m->size) {
        RwUInt32 grown = m->size + (length > RWC_MEMORY_STEP ? length : RWC_MEMORY_STEP);
        RwUInt8 *block = (RwUInt8 *)RWC_ALLOC_REALLOC(m->block, grown, RWC_MEMORY_GROW_HINT);

        if (!block)
            return RWC_FALSE;
        m->block = block;
        m->size = grown;
    }
    return RWC_TRUE;
}

// FUN_003E2910
RwUInt32 RwStreamRead(RwcStream *stream, void *buffer, RwUInt32 length)
{
    switch (stream->type) {
    case RWC_STREAM_FILE:
    case RWC_STREAM_FILENAME: {
        RwUInt32 count = func_003ddf80(buffer, 1, length, stream->u.file);

        if (count != length)      /* a short read: the end of the file, or a failure of the file system */
            rwcReportError(1, RwFeof(stream->u.file) ? RWC_ERR_SHORT : RWC_ERR_READ);
        return count;
    }
    case RWC_STREAM_MEMORY: {
        RwcStreamMemory *m = &stream->u.memory;
        RwUInt32 count = length;

        if (m->position + count > m->size) {
            rwcReportError(1, RWC_ERR_SHORT);
            count = m->size - m->position;
        }
        memcpy(buffer, m->block + m->position, count);
        m->position += count;
        return count;
    }
    case RWC_STREAM_CUSTOM:
        return (RwUInt32)stream->u.custom.read(stream->u.custom.data, buffer, length);
    }
    return 0;
}

// FUN_003E2AB0
RwcStream *RwStreamWrite(RwcStream *stream, const void *buffer, RwUInt32 length)
{
    switch (stream->type) {
    case RWC_STREAM_FILE:
    case RWC_STREAM_FILENAME:
        if (func_003ddfd0(buffer, 1, length, stream->u.file) != length) {
            rwcReportError(1, RWC_ERR_WRITE);
            return 0;
        }
        return stream;
    case RWC_STREAM_MEMORY: {
        RwcStreamMemory *m = &stream->u.memory;

        if (!rwcMemoryReserve(m, length))
            return 0;
        memcpy(m->block + m->position, buffer, length);
        m->position += length;
        return stream;
    }
    case RWC_STREAM_CUSTOM:
        if (!stream->u.custom.write(stream->u.custom.data, buffer, length))
            return 0;
        return stream;
    }
    return 0;
}

// FUN_003E2CE0
RwcStream *RwStreamSkip(RwcStream *stream, RwUInt32 length)
{
    if (length == 0)      /* nothing to skip: nothing is asked of the file or the callback */
        return stream;
    switch (stream->type) {
    case RWC_STREAM_FILE:
    case RWC_STREAM_FILENAME:
        if (func_003de020(stream->u.file, (RwInt32)length, 1) != 0)
            return 0;
        return stream;
    case RWC_STREAM_MEMORY: {
        RwcStreamMemory *m = &stream->u.memory;

        if (m->position + length > m->size) {      /* skipping past the end stops at the end */
            rwcReportError(1, RWC_ERR_SHORT);
            m->position = m->size;
            return 0;
        }
        m->position += length;
        return stream;
    }
    case RWC_STREAM_CUSTOM:
        if (!stream->u.custom.skip(stream->u.custom.data, length))
            return 0;
        return stream;
    }
    return 0;
}

// FUN_003E2E40
RwBool RwStreamClose(RwcStream *stream, RwcMemoryRegion *region)
{
    RwBool ok = RWC_TRUE;

    switch (stream->type) {
    case RWC_STREAM_FILENAME:
        ok = RwFclose(stream->u.file) == 0;
        break;
    case RWC_STREAM_MEMORY:
        if ((stream->access & RWC_ACCESS_WRITE) && region) {
            region->start = stream->u.memory.block;
            region->length = stream->u.memory.position;
        }
        break;
    case RWC_STREAM_CUSTOM:
        stream->u.custom.close(stream->u.custom.data);
        break;
    }
    RWC_ALLOC_FREELIST_FREE(RWC_STREAM->freeList, stream);
    return ok;
}

// FUN_003E2F60
RwcStream *RwStreamOpen(RwUInt32 type, RwUInt32 access, const void *data)
{
    RwcStream *stream = (RwcStream *)RWC_ALLOC_FREELIST_ALLOC(RWC_STREAM->freeList, RWC_STREAM_HINT);

    if (!stream)
        return 0;
    if (!_rwStreamInitialize(stream, RWC_TRUE, type, access, data)) {
        RWC_ALLOC_FREELIST_FREE(RWC_STREAM->freeList, stream);
        return 0;
    }
    return stream;
}
