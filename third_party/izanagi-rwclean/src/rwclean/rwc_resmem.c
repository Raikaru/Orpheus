/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the resource arena's heap (docs/rw_clean.md, plcore-res).
 *
 * A heap is a header of two words (the first block, the lowest free block) followed by blocks in address order. A
 * block is a 0x20-byte header (the heap, next, previous, size of its data, in-use flag) and its data; sizes are multiples of 0x20. */
#include "rwc.h"

typedef struct RwcResBlock {
    struct RwcResHeap *heap;
    struct RwcResBlock *next;
    struct RwcResBlock *prev;
    RwUInt32 size;
    RwUInt32 used;
    RwUInt32 pad[3];
} RwcResBlock;

typedef struct RwcResHeap {
    RwcResBlock *first;
    RwcResBlock *spare;
} RwcResHeap;

_Static_assert(sizeof(RwcResBlock) == 0x20, "a resource heap block header is 0x20 bytes");

#define RWC_BLOCK_HEADER 0x20u

/* Cuts the tail of a free block off as a free block of its own when what is left can hold more than an empty block's worth: the block then
 * has `size` bytes of data. Returns whether it was cut. */
// FUN_003E4420
RwBool rwcResSplitBlock(RwcResBlock *block, RwUInt32 size)
{
    RwUInt32 left = block->size - size;
    RwcResBlock *tail;

    if (left <= RWC_BLOCK_HEADER + 0x20)
        return RWC_FALSE;
    tail = (RwcResBlock *)((RwUInt8 *)block + RWC_BLOCK_HEADER + size);
    tail->heap = block->heap;
    tail->next = block->next;
    tail->prev = block;
    tail->size = left - RWC_BLOCK_HEADER;
    tail->used = 0;
    if (block->next)
        block->next->prev = tail;
    block->next = tail;
    block->size = size;
    return RWC_TRUE;
}

// FUN_003E44B0
RwBool _rwResHeapInit(RwcResHeap *heap, RwUInt32 size)
{
    RwcResBlock *block = (RwcResBlock *)(((RwUInt32)heap + 0x08 + 0x1F) & ~0x1Fu);
    RwInt32 data = (RwInt32)((((RwUInt32)heap + size) & ~0x1Fu) - (RwUInt32)block - RWC_BLOCK_HEADER);

    if (data <= 0)             /* no room for a block: nothing is written */
        return RWC_FALSE;
    heap->first = block;
    heap->spare = block;
    block->heap = heap;
    block->next = 0;
    block->prev = 0;
    block->size = (RwUInt32)data;
    block->used = 0;
    return RWC_TRUE;
}

// FUN_003E45F0
void *_rwResHeapAlloc(RwcResHeap *heap, RwUInt32 size)
{
    RwcResBlock *block;

    size = (size + 0x1F) & ~0x1Fu;
    for (block = heap->spare; block; block = block->next) {
        if (!block->used && block->size >= size) {
            RwBool cut = rwcResSplitBlock(block, size);

            block->used = 1;
            if (block == heap->spare) {      /* the lowest free block was taken: the hint moves to what is left of it, or to the next free block */
                RwcResBlock *free = block->next;

                while (!cut && free && free->used)
                    free = free->next;
                heap->spare = free;
            }
            return (RwUInt8 *)block + RWC_BLOCK_HEADER;
        }
    }
    return 0;
}

// FUN_003E4520
void _rwResHeapFree(void *data)
{
    RwcResBlock *block = (RwcResBlock *)((RwUInt8 *)data - RWC_BLOCK_HEADER);
    RwcResHeap *heap = block->heap;
    RwcResBlock *next;
    RwcResBlock *prev = block->prev;

    block->used = 0;
    if (prev && !prev->used) {          /* the block joins the free block before it ... */
        prev->size += block->size + RWC_BLOCK_HEADER;
        prev->next = block->next;
        if (block->next)
            block->next->prev = prev;
        if (heap->spare == block)
            heap->spare = prev;
        block = prev;
    }
    next = block->next;
    if (next && !next->used) {          /* ... and the free block after it joins that */
        block->size += next->size + RWC_BLOCK_HEADER;
        block->next = next->next;
        if (next->next)
            next->next->prev = block;
        if (heap->spare == next)
            heap->spare = block;
    }
    if (!heap->spare || block < heap->spare)
        heap->spare = block;
}
