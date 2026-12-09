/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the engine's free lists (docs/rw_clean.md, plcore-mem).
 *
 * A free list hands out fixed-size entries from blocks. Its descriptor holds the entry size (rounded up to the
 * alignment), the entries per block, the bytes of the in-use bitmap, the alignment, the circular list of its blocks, the
 * flags and its link in the engine's list of all free lists. A block is a link, the bitmap (one bit per entry, the first
 * entry in the top bit of the first byte) and then the entries, the first at the next aligned address. An allocation takes
 * the first clear bit of the first block that has one, starting at the head; with none free a new block goes to the head.
 * A free clears the bit of the entry's block. Descriptors that the caller does not supply are entries of a free list of
 * their own. The program's allocator slots serve the blocks. */
#include <stddef.h>
#define RWC_PLCORE 1
#include "rwc.h"

/* The retail memset (include/p4pc/libc_rename.h binds the name to it: 0x0043F9C8). */
void *memset(void *dst, int value, size_t count);
/* The retail memcpy (the same header: 0x0043F810). */
void *memcpy(void *dst, const void *src, size_t count);
/* The retail C library's allocator (the same header binds these names to 0x0043ECE8, 0x0043ED08, 0x00441558 and 0x0043C710). */
void *malloc(size_t size);
void free(void *block);
void *realloc(void *block, size_t size);
void *calloc(size_t count, size_t size);

typedef struct RwcLink {
    struct RwcLink *next;
    struct RwcLink *prev;
} RwcLink;

typedef struct RwcFreeList {
    RwInt32 entrySize;
    RwInt32 entriesPerBlock;
    RwInt32 bitmapBytes;
    RwInt32 alignment;
    RwcLink blocks;
    RwUInt32 flags;
    RwcLink link;
} RwcFreeList;

_Static_assert(sizeof(RwcLink) == 8, "a link is two words");
_Static_assert(sizeof(RwcFreeList) == 0x24, "a free list descriptor is 0x24 bytes");

#define RWC_FL_INPLACE 0x1u
#define RWC_BLOCK_HEADER 8

/* The engine's list of every free list, and the free list the descriptors come from. */
#define RWC_DESCRIPTORS ((RwcFreeList *)RWC_FREELIST_DESCRIPTORS)

static void rwcLinkInsertHead(RwcLink *head, RwcLink *link)
{
    link->next = head->next;
    link->prev = head;
    head->next->prev = link;
    head->next = link;
}

static void rwcLinkRemove(RwcLink *link)
{
    link->next->prev = link->prev;
    link->prev->next = link->next;
}

/* The first entry of a block: after the link and the bitmap, at the next multiple of the alignment. */
static RwUInt8 *rwcBlockEntries(const RwcFreeList *list, const RwcLink *block)
{
    RwUInt32 first = (RwUInt32)block + RWC_BLOCK_HEADER + (RwUInt32)list->bitmapBytes;
    RwUInt32 mask = (RwUInt32)list->alignment - 1;

    return (RwUInt8 *)((first + mask) & ~mask);
}

static RwUInt8 *rwcBlockBitmap(const RwcLink *block)
{
    return (RwUInt8 *)((RwUInt32)block + RWC_BLOCK_HEADER);
}

/* A new empty block at the head of the list; NULL when the allocator has none (nothing is reported). */
void *_rwFreeListAllocReal(RwcFreeList *list, RwUInt32 hint);
RwcFreeList *_rwFreeListFreeReal(RwcFreeList *list, void *entry);
void _RwFreeListFree(RwcFreeList *list);

static RwcLink *rwcAddBlock(RwcFreeList *list, RwUInt32 hint)
{
    RwUInt32 size = (RwUInt32)(list->entriesPerBlock * list->entrySize + RWC_BLOCK_HEADER + list->bitmapBytes + list->alignment - 1);
    RwcLink *block = (RwcLink *)RWC_ALLOC_MALLOC(size, hint);
    if (!block)
        return 0;
    memset(rwcBlockBitmap(block), 0, (size_t)list->bitmapBytes);
    rwcLinkInsertHead(&list->blocks, block);
    return block;
}

/* A descriptor's allocation carries the module byte of the caller's hint (bits 16..23) and nothing else. */
#define RWC_DESCRIPTOR_HINT_MASK 0x00FF0000u
#define RWC_FL_ALWAYS 0x2u

/* Creating a list. The list is `descriptor` (in place) or an entry of the descriptors' free list; entry sizes round up to the
 * alignment (a mask, so an alignment that is not a power of two rounds the way a mask does), an alignment of 0 is 16, the bitmap has a
 * bit per entry rounded up to bytes, and `blocks` empty blocks are allocated at once. */
// FUN_003E1030
RwcFreeList *RwFreeListCreateAndPreallocateSpace(RwInt32 entrySize, RwInt32 entriesPerBlock, RwInt32 alignment, RwInt32 blocks, RwcFreeList *descriptor,
                                                 RwUInt32 hint)
{
    RwcFreeList *list = descriptor;
    RwUInt32 mask;
    RwInt32 i;

    if (!list) {
        list = (RwcFreeList *)_rwFreeListAllocReal(RWC_DESCRIPTORS, hint & RWC_DESCRIPTOR_HINT_MASK);
        if (!list)
            return 0;
    }
    if (alignment == 0)
        alignment = 16;
    mask = (RwUInt32)alignment - 1;
    list->entrySize = (RwInt32)(((RwUInt32)entrySize + mask) & ~mask);
    list->entriesPerBlock = entriesPerBlock;
    list->bitmapBytes = (RwInt32)(((RwUInt32)entriesPerBlock + 7) >> 3);
    list->alignment = alignment;
    list->blocks.next = &list->blocks;
    list->blocks.prev = &list->blocks;
    list->flags = descriptor ? (RWC_FL_ALWAYS | RWC_FL_INPLACE) : RWC_FL_ALWAYS;
    for (i = 0; i < blocks; i++) {
        if (!rwcAddBlock(list, hint)) {      /* a block that cannot be had gives everything back and reports nothing */
            _RwFreeListFree(list);
            return 0;
        }
    }
    rwcLinkInsertHead((RwcLink *)RWC_FREELIST_LINKS_ADDR, &list->link);
    return list;
}

// FUN_003E1210
RwcFreeList *RwFreeListCreate(RwInt32 entrySize, RwInt32 entriesPerBlock, RwInt32 alignment, RwUInt32 hint)
{
    return RwFreeListCreateAndPreallocateSpace(entrySize, entriesPerBlock, alignment, 1, 0, hint);
}

/* The same call through the 16-byte entry the port's own code calls by its address (src/platform/rw_plugin_constructors.c declares it as returning the list's guest address as an integer). */
// FUN_003E1220
RwUInt32 func_003e1220(RwInt32 entrySize, RwInt32 entriesPerBlock, RwInt32 alignment, RwInt32 blocks, RwcFreeList *descriptor, RwUInt32 hint)
{
    return (RwUInt32)RwFreeListCreateAndPreallocateSpace(entrySize, entriesPerBlock, alignment, blocks, descriptor, hint);
}

// FUN_003E12F0
RwBool RwFreeListDestroy(RwcFreeList *list)
{
    rwcLinkRemove(&list->link);
    while (list->blocks.next != &list->blocks) {
        RwcLink *block = list->blocks.next;

        rwcLinkRemove(block);
        RWC_ALLOC_FREE(block);
    }
    if (!(list->flags & RWC_FL_INPLACE))
        RWC_ALLOC_FREELIST_FREE(RWC_DESCRIPTORS, list);
    return RWC_TRUE;
}

// FUN_003E13D0
void *_rwFreeListAllocReal(RwcFreeList *list, RwUInt32 hint)
{
    RwcLink *block;
    RwInt32 i;

    for (block = list->blocks.next; block != &list->blocks; block = block->next) {
        RwUInt8 *bitmap = rwcBlockBitmap(block);

        for (i = 0; i < list->bitmapBytes; i++) {
            if (bitmap[i] != 0xFF) {
                RwInt32 bit = 0;
                RwInt32 index;

                while (bitmap[i] & (0x80u >> bit))
                    bit++;
                index = i * 8 + bit;
                if (index >= list->entriesPerBlock)
                    break;      /* the clear bits left are past the last entry: this block is full */
                bitmap[i] |= (RwUInt8)(0x80u >> bit);
                return rwcBlockEntries(list, block) + index * list->entrySize;
            }
        }
    }
    block = rwcAddBlock(list, hint);
    if (!block)
        return 0;
    rwcBlockBitmap(block)[0] |= 0x80;
    return rwcBlockEntries(list, block);
}

// FUN_003E15A0
RwcFreeList *_rwFreeListFreeReal(RwcFreeList *list, void *entry)
{
    RwcLink *block;

    for (block = list->blocks.next; block != &list->blocks; block = block->next) {
        /* An address belongs to a block from the end of its bitmap up to and including that point plus the entries' bytes (not the aligned
         * first entry: probes of retail accept an address inside an entry's alignment padding, and the one just past the last entry). */
        RwUInt32 base = (RwUInt32)block + RWC_BLOCK_HEADER + (RwUInt32)list->bitmapBytes;
        RwUInt32 at = (RwUInt32)entry;

        if (at >= base && at <= base + (RwUInt32)(list->entriesPerBlock * list->entrySize)) {
            RwInt32 i = (RwInt32)((at - base) / (RwUInt32)list->entrySize);

            RwInt32 k;
            RwUInt8 *bitmap = rwcBlockBitmap(block);

            bitmap[i >> 3] &= (RwUInt8)~(0x80u >> (i & 7));
            for (k = 0; k < list->bitmapBytes && !bitmap[k]; k++) {
            }
            if (k == list->bitmapBytes) {      /* a block left empty goes back to the allocator, the list's last one too */
                rwcLinkRemove(block);
                RWC_ALLOC_FREE(block);
            }
            return list;
        }
    }
    return 0;      /* the entry is in none of the blocks (a second free after its block went back, a foreign pointer) */
}

/* Gives every block of a list back to the allocator (the list stays in the engine's list of lists); a list that is not in place goes
 * back to the descriptors' free list. */
// FUN_003E1230
void _RwFreeListFree(RwcFreeList *list)
{
    while (list->blocks.next != &list->blocks) {
        RwcLink *block = list->blocks.next;

        rwcLinkRemove(block);
        RWC_ALLOC_FREE(block);
    }
    if (!(list->flags & RWC_FL_INPLACE))
        _rwFreeListFreeReal(RWC_DESCRIPTORS, list);
}

/* Gives back the blocks that have no entry in use. Every block is taken out of the list in turn (the next one was read first) and
 * either freed or linked in again at the head, so the surviving blocks end up in reverse order. */
// FUN_003E1740
void rwcFreeListPurge(RwcFreeList *list)
{
    RwcLink *block = list->blocks.next;

    while (block != &list->blocks) {
        RwcLink *next = block->next;
        RwUInt8 *bitmap = rwcBlockBitmap(block);
        RwInt32 i;

        for (i = 0; i < list->bitmapBytes && !bitmap[i]; i++) {
        }
        rwcLinkRemove(block);
        if (i == list->bitmapBytes)
            RWC_ALLOC_FREE(block);
        else
            rwcLinkInsertHead(&list->blocks, block);
        block = next;
    }
}

/* Calls back for every entry in use, block by block from the head, entries in ascending order. Each block's bitmap is copied first (the callback may free entries,
 * and a block left empty goes back to the allocator: the copy, from the allocator with the hint 0x10000, is what is walked and is freed after the block). */
#define RWC_FORALL_HINT 0x00010000u
// FUN_003E18C0
RwcFreeList *RwFreeListForAllUsed(RwcFreeList *list, void (*callBack)(void *entry, void *data), void *data)
{
    RwcLink *block;

    for (block = list->blocks.next; block != &list->blocks; block = block->next) {
        RwUInt8 *copy = (RwUInt8 *)RWC_ALLOC_MALLOC((RwUInt32)list->bitmapBytes, RWC_FORALL_HINT);
        RwUInt8 *entry = rwcBlockEntries(list, block);
        RwInt32 i;

        memcpy(copy, rwcBlockBitmap(block), (size_t)list->bitmapBytes);
        for (i = 0; i < list->entriesPerBlock; i++) {
            if (copy[i >> 3] & (0x80u >> (i & 7)))
                callBack(entry + i * list->entrySize, data);
        }
        RWC_ALLOC_FREE(copy);
    }
    return list;
}

// FUN_003E1A70
void RwFreeListPurgeAllFreeLists(void)
{
    RwcLink *head = (RwcLink *)RWC_FREELIST_LINKS_ADDR;
    RwcLink *link;

    for (link = head->next; link != head; link = link->next)
        rwcFreeListPurge((RwcFreeList *)((RwUInt8 *)link - __builtin_offsetof(RwcFreeList, link)));
}

/* The allocator the engine uses when the application gives none (RwEngineInit with a NULL RwMemoryFunctions): the C library's (the hint ignored by malloc and realloc, see calloc below). The free slot
 * holds the library's free itself. */
// FUN_003E1AE0
void *rwcDefaultMalloc(RwUInt32 size, RwUInt32 hint)
{
    (void)hint;
    return malloc(size);
}

// FUN_003E1AF0
void *rwcDefaultRealloc(void *block, RwUInt32 size, RwUInt32 hint)
{
    (void)hint;
    return realloc(block, size);
}

// FUN_003E1B00
void *rwcDefaultCalloc(RwUInt32 size, RwUInt32 hint)
{
    return calloc(size, hint);      /* both arguments go to the library's calloc as they come (count = the size, size = the hint): retail's wrapper is a plain jump to it */
}

/* The engine's memory module: the list of every free list starts empty and the descriptors' own free list (in place) is the first list. */
// FUN_003E1B10
RwBool _rwMemoryOpen(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcLink *head = (RwcLink *)RWC_FREELIST_LINKS_ADDR;

    const RwcMemoryFunctions *memFuncs = (const RwcMemoryFunctions *)instance;

    (void)offset;
    (void)size;
    /* The application's four allocator functions (the RwMemoryFunctions RwEngineInit hands to the open) are copied word for word into the engine's first four
     * allocator slots (a NULL word stays NULL); with no RwMemoryFunctions the slots get the defaults. */
    if (memFuncs) {
        RWC_ALLOC_MALLOC = memFuncs->mallocFn;
        RWC_ALLOC_FREE = memFuncs->freeFn;
        RWC_ALLOC_REALLOC = memFuncs->reallocFn;
        RWC_ALLOC_CALLOC = memFuncs->callocFn;
    } else {
        RWC_ALLOC_MALLOC = rwcDefaultMalloc;
        RWC_ALLOC_FREE = free;
        RWC_ALLOC_REALLOC = rwcDefaultRealloc;
        RWC_ALLOC_CALLOC = rwcDefaultCalloc;
    }
    /* The list of lists is made empty before the descriptors' list is created (creating a list links it in at the head, and a first open meets
     * zeros or whatever the area held: retail never follows the words that were there); the descriptors' own list then leaves it again. */
    head->next = head;
    head->prev = head;
    RwFreeListCreateAndPreallocateSpace(0x24, 16, 16, 0, RWC_DESCRIPTORS, 0);
    head->next = head;
    head->prev = head;
    RWC_MEMORY_OPEN = 1;
    RWC_MEMORY_DESCRIPTORS_WORD = (RwUInt32)RWC_DESCRIPTORS;
    return RWC_TRUE;
}

// FUN_003E1C30
void _rwMemoryClose(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcLink *head = (RwcLink *)RWC_FREELIST_LINKS_ADDR;

    (void)instance;
    (void)offset;
    (void)size;
    while (head->next != head) {
        RwcLink *link = head->next;

        rwcLinkRemove(link);
        _RwFreeListFree((RwcFreeList *)((RwUInt8 *)link - __builtin_offsetof(RwcFreeList, link)));
    }
    _RwFreeListFree(RWC_DESCRIPTORS);
    RWC_MEMORY_OPEN = 0;
    RWC_MEMORY_DESCRIPTORS_WORD = 0;
}
