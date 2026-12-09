/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the growable entry list, RwSList (docs/rw_clean.md, plcore-list).
 *
 * A list is a 16-byte header (the entry array, the number of entries in use, the number of entries the array holds, the
 * size of one entry) with the array in a block of its own. The engine's allocator slots serve both. */
#define RWC_PLCORE 1
#include "rwc.h"

typedef struct RwcSList {
    RwUInt8 *elements;
    RwInt32 numFilled;
    RwInt32 numAlloced;
    RwInt32 entrySize;
} RwcSList;

_Static_assert(sizeof(RwcSList) == 16, "RwSList is 16 bytes");

#define RWC_SLIST_HEADER_HINT 0x00030000
#define RWC_SLIST_ARRAY_HINT 0x01000000
#define RWC_SLIST_INITIAL_ENTRIES 20
#define RWC_ERR_NOMEM 0x80000013

/* The address of entry `index`: the sum wraps in 32 bits, as the game's addresses do. */
static RwUInt8 *rwcListAt(const RwcSList *list, RwInt32 index)
{
    return (RwUInt8 *)((RwUInt32)list->elements + (RwUInt32)(index * list->entrySize));
}

// FUN_003DF5D0
RwcSList *_rwSListCreate(RwInt32 entrySize, RwUInt32 hint)
{
    RwcSList *list = (RwcSList *)RWC_ALLOC_MALLOC(sizeof(RwcSList), RWC_SLIST_HEADER_HINT);

    if (!list) {
        rwcReportError(1, RWC_ERR_NOMEM);
        return 0;
    }
    list->numAlloced = RWC_SLIST_INITIAL_ENTRIES;
    list->entrySize = entrySize;
    list->numFilled = 0;
    list->elements = (RwUInt8 *)RWC_ALLOC_MALLOC((RwUInt32)(entrySize * RWC_SLIST_INITIAL_ENTRIES), RWC_SLIST_ARRAY_HINT | hint);
    if (!list->elements) {
        rwcReportError(1, RWC_ERR_NOMEM);
        RWC_ALLOC_FREE(list);
        return 0;
    }
    return list;
}

// FUN_003DF6E0
void *_rwSListGetNewEntry(RwcSList *list, RwUInt32 hint)
{
    RwUInt8 *entry;

    if (list->numFilled >= list->numAlloced) {
        RwInt32 grown = list->numAlloced + list->numAlloced / 4;
        RwUInt8 *elements = (RwUInt8 *)RWC_ALLOC_REALLOC(list->elements, (RwUInt32)(grown * list->entrySize), RWC_SLIST_ARRAY_HINT | hint);

        if (!elements) {
            rwcReportError(1, RWC_ERR_NOMEM);
            return 0;
        }
        list->elements = elements;
        list->numAlloced = grown;
    }
    entry = rwcListAt(list, list->numFilled);
    list->numFilled++;
    return entry;
}

// FUN_003DF7E0
void _rwSListDestroyEndEntries(RwcSList *list, RwInt32 amount)
{
    list->numFilled -= amount;
}

// FUN_003DF7F0
RwBool _rwSListDestroy(RwcSList *list)
{
    if (list->elements && list->numAlloced > 0) {     /* an array is released only while the header says it holds entries */
        RWC_ALLOC_FREE(list->elements);
        list->elements = 0;
        list->numAlloced = 0;
    }
    RWC_ALLOC_FREE(list);
    return RWC_TRUE;
}

// FUN_003DF860
RwInt32 _rwSListGetNumEntries(const RwcSList *list)
{
    return list->numFilled;
}

// FUN_003DF870
void *_rwSListGetEntry(const RwcSList *list, RwInt32 index)
{
    return rwcListAt(list, index);
}

// FUN_003DF890
void *_rwSListGetArray(const RwcSList *list)
{
    return list->elements;
}

// FUN_003DF8A0
void *_rwSListGetEnd(const RwcSList *list)
{
    return rwcListAt(list, list->numFilled);
}

// FUN_003D5300
RwBool _rwSListDestroyArray(void *array)
{
    RWC_ALLOC_FREE(array);
    return RWC_TRUE;
}
