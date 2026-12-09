/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the plugin registry (docs/rw_clean.md, plcore-registry).
 *
 * An object type (a frame, a camera, a raster, ...) keeps a registry of the plugins attached to it. A registry is six words: the size the
 * object has now, its size before any plugin, the most it may grow to, a flag the program never reads here, and the first and last entry.
 * A plugin is an entry (0x3c bytes, from the module's free list): the offset of its data inside the object, its size, its id, five stream
 * callbacks (read, write, size, always, rights), three object callbacks (construct, destruct, copy), a spare word, the neighbours and the
 * registry. Entries are appended, so a registry walks in the order the plugins were added; plugins can only be added before the engine
 * is open (between its init and its open). The objects' own create/destroy/clone functions call the registry's Init/DeInit/Copy, and the
 * binary reader/writer call the data-chunk functions on the extension chunk that ends an object's data. */
#define RWC_PLCORE 1
#include "rwc.h"

typedef struct RwcPluginRegistry RwcPluginRegistry;
typedef struct RwcPluginEntry RwcPluginEntry;

typedef void *(*RwcPluginConstruct)(void *object, RwInt32 offset, RwInt32 size);
typedef void *(*RwcPluginDestruct)(void *object, RwInt32 offset, RwInt32 size);
typedef void *(*RwcPluginCopy)(void *dst, const void *src, RwInt32 offset, RwInt32 size);
typedef void *(*RwcPluginRead)(void *stream, RwInt32 length, void *object, RwInt32 offset, RwInt32 size);
typedef void *(*RwcPluginWrite)(void *stream, RwInt32 length, const void *object, RwInt32 offset, RwInt32 size);
typedef RwInt32 (*RwcPluginGetSize)(const void *object, RwInt32 offset, RwInt32 size);
typedef RwBool (*RwcPluginAlways)(void *object, RwInt32 offset, RwInt32 size);
typedef RwBool (*RwcPluginRights)(void *object, RwInt32 offset, RwInt32 size, RwUInt32 extra);

struct RwcPluginEntry {
    RwInt32 offset;
    RwInt32 size;
    RwUInt32 pluginID;
    RwcPluginRead readCB;
    RwcPluginWrite writeCB;
    RwcPluginGetSize getSizeCB;
    RwcPluginAlways alwaysCB;
    RwcPluginRights rightsCB;
    RwcPluginConstruct constructCB;
    RwcPluginDestruct destructCB;
    RwcPluginCopy copyCB;
    RwUInt32 spare;
    RwcPluginEntry *next;
    RwcPluginEntry *prev;
    RwcPluginRegistry *registry;
};

struct RwcPluginRegistry {
    RwInt32 sizeOfStruct;
    RwInt32 origSizeOfStruct;
    RwInt32 maxSizeOfStruct;
    RwInt32 staticAlloc;
    RwcPluginEntry *firstEntry;
    RwcPluginEntry *lastEntry;
};

_Static_assert(sizeof(RwcPluginEntry) == 0x3c, "a plugin entry is 0x3c bytes");
_Static_assert(sizeof(RwcPluginRegistry) == 0x18, "a plugin registry is six words");
_Static_assert(__builtin_offsetof(RwcPluginEntry, registry) == 0x38, "an entry's registry is at 0x38");

#define RWC_PLUGIN_HINT 0x00040000u
#define RWC_PLUGIN_LIST_ALIGN 4
#define RWC_ERR_PLUGIN_LATE 0x80000017
#define RWC_ID_EXTENSION 3
#define RWC_CHUNK_HEADER 12
#define RWC_LIBRARY_VERSION 0x37002u
#define RWC_LIBRARY_BUILD 0x37u

#define RWC_PLUGIN_FREELIST RWC_PLUGIN_FREELIST_WORD

void *RwFreeListCreateAndPreallocateSpace(RwInt32 entrySize, RwInt32 entriesPerBlock, RwInt32 alignment, RwInt32 numBlocksToPreallocate,
                                          void *inPlaceSpaceForFreeListStruct, RwUInt32 hint);
RwBool RwFreeListDestroy(void *freeList);
void *RwFreeListForAllUsed(void *list, void (*callBack)(void *entry, void *data), void *data);
RwBool RwStreamFindChunk(void *stream, RwUInt32 type, RwUInt32 *length, RwUInt32 *version);
RwBool RwStreamReadChunkHeader(void *stream, RwUInt32 *type, RwUInt32 *length, RwUInt32 *version, RwUInt32 *build);
void *_rwStreamWriteVersionedChunkHeader(void *stream, RwUInt32 type, RwUInt32 size, RwUInt32 version, RwUInt32 build);
void *RwStreamSkip(void *stream, RwUInt32 length);

/* The callbacks an entry gets when the plugin gives none: each returns its first argument. */
// FUN_003E3800
void *rwcPluginDefaultConstruct(void *object, RwInt32 offset, RwInt32 size)
{
    (void)offset;
    (void)size;
    return object;
}

// FUN_003E3810
void *rwcPluginDefaultDestruct(void *object, RwInt32 offset, RwInt32 size)
{
    (void)offset;
    (void)size;
    return object;
}

// FUN_003E3820
void *rwcPluginDefaultCopy(void *dst, const void *src, RwInt32 offset, RwInt32 size)
{
    (void)src;
    (void)offset;
    (void)size;
    return dst;
}

/* The entries' free list parameters (the words RwPluginRegistrySetFreeListCreateParams sets; the program's data holds 0x40 entries to a block and one block at once). */
void RwPluginRegistrySetFreeListCreateParams(RwInt32 blockSize, RwInt32 numBlocksToPrealloc)
{
    RWC_PLUGIN_LIST_PARAMS[0] = blockSize;
    RWC_PLUGIN_LIST_PARAMS[1] = numBlocksToPrealloc;
}

/* Reserves room for the plugins of a statically allocated object: the registry may grow to `size` and says so. (Neither program links this function: written from
 * the documented API, not verified.) */
RwBool _rwPluginRegistrySetStaticPluginsSize(RwcPluginRegistry *reg, RwInt32 size)
{
    reg->staticAlloc = 1;
    reg->maxSizeOfStruct = size;
    return RWC_TRUE;
}

/* The module's open: the entries' free list (60-byte entries, the parameters' entries to a block, 4-aligned, the parameters' blocks at once, in place at the descriptor
 * the program keeps for it). */
// FUN_003E3630
RwBool _rwPluginRegistryOpen(void)
{
    RWC_PLUGIN_FREELIST_WORD = RwFreeListCreateAndPreallocateSpace(sizeof(RwcPluginEntry), RWC_PLUGIN_LIST_PARAMS[0], RWC_PLUGIN_LIST_ALIGN,
                                                                           RWC_PLUGIN_LIST_PARAMS[1], RWC_PLUGIN_FREELIST_DESC, RWC_PLUGIN_HINT);
    return RWC_PLUGIN_FREELIST_WORD != 0;
}

/* Gives an entry back to the list; its registry forgets all its plugins (size back to the original, no entries). */
// FUN_003E3680
void *rwDestroyEntry(RwcPluginEntry *entry, void *list)
{
    RwcPluginRegistry *reg = entry->registry;

    reg->sizeOfStruct = reg->origSizeOfStruct;
    reg->firstEntry = 0;
    reg->lastEntry = 0;
    return ((void *(*)(void *, void *))RWC_ALLOC_FREELIST_FREE)(list, entry);      /* the slot returns the list */
}

// FUN_003E36C0
RwBool _rwPluginRegistryClose(void)
{
    RwFreeListForAllUsed(RWC_PLUGIN_FREELIST, (void (*)(void *, void *))rwDestroyEntry, RWC_PLUGIN_FREELIST);
    RwFreeListDestroy(RWC_PLUGIN_FREELIST);
    RWC_PLUGIN_FREELIST_WORD = 0;
    return RWC_TRUE;
}

static RwcPluginEntry *rwcFindEntry(RwcPluginRegistry *reg, RwUInt32 pluginID)
{
    RwcPluginEntry *e;

    for (e = reg->firstEntry; e; e = e->next)
        if (e->pluginID == pluginID)
            return e;
    return 0;
}

// FUN_003E3830
RwInt32 _rwPluginRegistryGetPluginOffset(RwcPluginRegistry *reg, RwUInt32 pluginID)
{
    RwcPluginEntry *e = rwcFindEntry(reg, pluginID);

    return e ? e->offset : -1;
}

// FUN_003E3870
RwInt32 _rwPluginRegistryAddPlugin(RwcPluginRegistry *reg, RwInt32 size, RwUInt32 pluginID, RwcPluginConstruct constructCB,
                                   RwcPluginDestruct destructCB, RwcPluginCopy copyCB)
{
    RwcPluginEntry *e;
    RwInt32 rounded;

    if (RWC_ENGINE_OPENED) {
        rwcReportError(1, RWC_ERR_PLUGIN_LATE);
        return -1;
    }
    e = rwcFindEntry(reg, pluginID);      /* a plugin id that is already registered is reported the same way and gives its offset back (nothing is added) */
    if (e) {
        rwcReportError(1, RWC_ERR_PLUGIN_LATE);
        return e->offset;
    }
    rounded = (RwInt32)(((RwUInt32)size + 3u) & ~3u);      /* the registry grows by the size rounded up to a word */
    if (reg->maxSizeOfStruct != 0 && reg->sizeOfStruct + rounded > reg->maxSizeOfStruct)      /* a maximum of 0 is no limit; the comparison is signed */
        return -1;
    e = (RwcPluginEntry *)RWC_ALLOC_FREELIST_ALLOC(RWC_PLUGIN_FREELIST, RWC_PLUGIN_HINT);      /* through the engine's free-list slot, as the library's macros do */
    if (!e)
        return -1;
    e->offset = reg->sizeOfStruct;
    e->size = size;
    e->pluginID = pluginID;
    e->readCB = 0;
    e->writeCB = 0;
    e->getSizeCB = 0;
    e->alwaysCB = 0;
    e->rightsCB = 0;
    e->constructCB = constructCB ? constructCB : rwcPluginDefaultConstruct;
    e->destructCB = destructCB ? destructCB : rwcPluginDefaultDestruct;
    e->copyCB = copyCB ? copyCB : rwcPluginDefaultCopy;
    e->spare = 0;
    e->next = 0;
    e->registry = reg;
    if (reg->firstEntry) {      /* the first entry decides: an empty registry's last word is never read */
        e->prev = reg->lastEntry;
        reg->lastEntry->next = e;
    } else {
        e->prev = 0;
        reg->firstEntry = e;
    }
    reg->lastEntry = e;
    reg->sizeOfStruct += rounded;
    return e->offset;
}

// FUN_003E3020
RwInt32 _rwPluginRegistryAddPluginStream(RwcPluginRegistry *reg, RwUInt32 pluginID, RwcPluginRead readCB, RwcPluginWrite writeCB,
                                         RwcPluginGetSize getSizeCB)
{
    RwcPluginEntry *e = rwcFindEntry(reg, pluginID);

    if (!e)
        return -1;
    e->readCB = readCB;
    e->writeCB = writeCB;
    e->getSizeCB = getSizeCB;
    return e->offset;
}

// FUN_003E3070
RwInt32 _rwPluginRegistryAddPlgnStrmlwysCB(RwcPluginRegistry *reg, RwUInt32 pluginID, RwcPluginAlways alwaysCB)
{
    RwcPluginEntry *e = rwcFindEntry(reg, pluginID);

    if (!e)
        return -1;
    e->alwaysCB = alwaysCB;
    return e->offset;
}

// FUN_003E30C0
RwInt32 _rwPluginRegistryAddPlgnStrmRightsCB(RwcPluginRegistry *reg, RwUInt32 pluginID, RwcPluginRights rightsCB)
{
    RwcPluginEntry *e = rwcFindEntry(reg, pluginID);

    if (!e)
        return -1;
    e->rightsCB = rightsCB;
    return e->offset;
}

// FUN_003E3B70
RwcPluginRegistry *_rwPluginRegistryInitObject(RwcPluginRegistry *reg, void *object)
{
    RwcPluginEntry *e, *done;

    for (e = reg->firstEntry; e; e = e->next) {
        if (!e->constructCB(object, e->offset, e->size)) {      /* a constructor that fails: the ones before it are destroyed (last first) */
            for (done = e->prev; done; done = done->prev)
                done->destructCB(object, done->offset, done->size);
            return 0;
        }
    }
    return reg;
}

// FUN_003E3C20
RwcPluginRegistry *_rwPluginRegistryDeInitObject(RwcPluginRegistry *reg, void *object)
{
    RwcPluginEntry *e;

    for (e = reg->lastEntry; e; e = e->prev)
        e->destructCB(object, e->offset, e->size);
    return reg;
}

// FUN_003E3C90
RwcPluginRegistry *_rwPluginRegistryCopyObject(RwcPluginRegistry *reg, void *dst, const void *src)
{
    RwcPluginEntry *e;

    for (e = reg->firstEntry; e; e = e->next)
        e->copyCB(dst, src, e->offset, e->size);
    return reg;
}

// FUN_003E32F0
RwcPluginRegistry *_rwPluginRegistryInvokeRights(RwcPluginRegistry *reg, RwUInt32 pluginID, void *object, RwUInt32 extra)
{
    RwcPluginEntry *e = rwcFindEntry(reg, pluginID);

    if (e && e->rightsCB && e->rightsCB(object, e->offset, e->size, extra))
        return reg;
    return 0;
}

// FUN_003E3370
RwInt32 _rwPluginRegistryGetSize(RwcPluginRegistry *reg, const void *object)
{
    RwcPluginEntry *e;
    RwInt32 total = 0;

    for (e = reg->firstEntry; e; e = e->next)
        if (e->getSizeCB) {
            RwInt32 s = e->getSizeCB(object, e->offset, e->size);

            if (s > 0)
                total += s + RWC_CHUNK_HEADER;
        }
    return total;
}

// FUN_003E33F0
RwcPluginRegistry *_rwPluginRegistryWriteDataChunks(RwcPluginRegistry *reg, void *stream, const void *object)
{
    RwcPluginEntry *e;
    RwInt32 total = _rwPluginRegistryGetSize(reg, object);

    if (!_rwStreamWriteVersionedChunkHeader(stream, RWC_ID_EXTENSION, (RwUInt32)total, RWC_LIBRARY_VERSION, RWC_LIBRARY_BUILD))
        return 0;
    for (e = reg->firstEntry; e; e = e->next)
        if (e->getSizeCB && e->writeCB) {
            RwInt32 s = e->getSizeCB(object, e->offset, e->size);

            if (s > 0) {
                if (!_rwStreamWriteVersionedChunkHeader(stream, e->pluginID, (RwUInt32)s, RWC_LIBRARY_VERSION, RWC_LIBRARY_BUILD))
                    return 0;
                if (!e->writeCB(stream, s, object, e->offset, e->size))
                    return 0;
            }
        }
    return reg;
}

// FUN_003E3110
RwcPluginRegistry *_rwPluginRegistryReadDataChunks(RwcPluginRegistry *reg, void *stream, void *object)
{
    RwcPluginEntry *e;
    RwUInt32 length;
    RwUInt32 remaining;      /* unsigned: chunks that claim more than the extension holds make it wrap and the walk goes on until the stream ends */

    if (!RwStreamFindChunk(stream, RWC_ID_EXTENSION, &length, 0))
        return 0;
    remaining = length;
    while (remaining > 0) {
        RwUInt32 type, chunkLength;

        if (!RwStreamReadChunkHeader(stream, &type, &chunkLength, 0, 0))
            return 0;
        remaining -= chunkLength + RWC_CHUNK_HEADER;
        for (e = reg->firstEntry; e; e = e->next)
            if (e->pluginID == type && e->readCB)
                break;
        if (e) {
            if (!e->readCB(stream, (RwInt32)chunkLength, object, e->offset, e->size))
                return 0;
        } else if (!RwStreamSkip(stream, chunkLength)) {
            return 0;
        }
    }
    for (e = reg->firstEntry; e; e = e->next)
        if (e->alwaysCB && !e->alwaysCB(object, e->offset, e->size))      /* an always callback that refuses ends the walk and the read */
            return 0;
    return reg;
}

// FUN_003E3560
RwcPluginRegistry *_rwPluginRegistrySkipDataChunks(RwcPluginRegistry *reg, void *stream)
{
    RwUInt32 length;
    RwUInt32 remaining;      /* unsigned: chunks that claim more than the extension holds make it wrap and the walk goes on until the stream ends */

    if (!RwStreamFindChunk(stream, RWC_ID_EXTENSION, &length, 0))
        return 0;
    remaining = length;
    while (remaining > 0) {
        RwUInt32 chunkLength;

        if (!RwStreamReadChunkHeader(stream, 0, &chunkLength, 0, 0))
            return 0;
        if (!RwStreamSkip(stream, chunkLength))
            return 0;
        remaining -= chunkLength + RWC_CHUNK_HEADER;
    }
    return reg;
}
