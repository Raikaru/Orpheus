/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the resource arena's entries (docs/rw_clean.md, plcore-res).
 *
 * Objects that can be rebuilt (a renderer's cached copies) live in an arena as entries: a 0x18-byte header (link, size of the data, owner,
 * the owner's reference to the entry, destroy notification) and the data. An entry is on one of two lists: new entries go to the current one;
 * a purge makes every entry old. When the arena has no room, entries are given back oldest first (the old list's, then the current list's,
 * counting the bytes of the latter), each telling its owner. */
#define RWC_PLCORE 1
#include "rwc.h"
#include <stddef.h>

typedef struct RwcResLink {
    struct RwcResLink *next, *prev;
} RwcResLink;

typedef struct RwcResEntry {
    RwcResLink link;
    RwInt32 size;
    void *owner;
    struct RwcResEntry **ownerRef;
    void (*destroy)(struct RwcResEntry *);
} RwcResEntry;

typedef struct RwcResGlobals {
    RwUInt32 arenaSize;
    RwUInt32 used;
    RwUInt32 evicted;       /* bytes given back from the current list */
    void *heap;
    RwcResLink lists[2];
    RwcResLink *old;
    RwcResLink *cur;
} RwcResGlobals;

_Static_assert(sizeof(RwcResEntry) == 0x18, "a resource entry header is 0x18 bytes");
_Static_assert(sizeof(RwcResGlobals) == 0x28, "the resource module's globals are 0x28 bytes");

#define RWC_RES RWC_MODULE_GLOBALS(RwcResGlobals, RWC_RES_MODULE)
#define RWC_RES_HINT 0x4040Bu
#define RWC_ERR_NOMEM 0x80000013
#define RWC_ERR_ARENA 0x0000000C

void *_rwResHeapAlloc(void *heap, RwUInt32 size);
void _rwResHeapFree(void *data);
RwBool _rwResHeapInit(void *heap, RwUInt32 size);

static void rwcListInit(RwcResLink *l)
{
    l->next = l;
    l->prev = l;
}

static RwBool rwcResInit(RwcResGlobals *g, RwUInt32 arenaSize)
{
    void *arena = 0;

    if (arenaSize) {      /* a zero size asks the allocator for nothing and leaves the module without a heap */
        arena = RWC_ALLOC_MALLOC(arenaSize, RWC_RES_HINT);
        if (!arena) {       /* nothing of the module's state is written */
            rwcReportError(1, RWC_ERR_NOMEM);
            return RWC_FALSE;
        }
    }
    g->arenaSize = arenaSize;
    g->used = 0;
    g->evicted = 0;
    g->heap = arena;
    if (arena)
        _rwResHeapInit(arena, arenaSize);
    rwcListInit(&g->lists[0]);
    rwcListInit(&g->lists[1]);
    g->old = &g->lists[1];
    g->cur = &g->lists[0];
    return RWC_TRUE;
}

// FUN_003E1CB0
RwBool ResourcesInit(RwcResGlobals *g, RwUInt32 arenaSize)
{
    return rwcResInit(g, arenaSize);
}

// FUN_003E1DB0
void *_rwResourcesOpen(void *instance, RwInt32 offset, RwInt32 size)
{
    (void)size;
    RWC_RES_MODULE.globalsOffset = offset;
    if (!rwcResInit(RWC_RES, RWC_RES_ARENA_SIZE_WORD))
        return 0;
    RWC_RES_MODULE.numInstances++;
    return instance;
}

// FUN_003E1EA0
RwBool RwResourcesEmptyArena(void);

RwBool RwResourcesFreeResEntry(RwcResEntry *entry)
{
    RwcResGlobals *g = RWC_RES;

    entry->link.next->prev = entry->link.prev;
    entry->link.prev->next = entry->link.next;
    if (entry->destroy)
        entry->destroy(entry);
    if (entry->ownerRef)
        *entry->ownerRef = 0;
    g->used -= (RwUInt32)entry->size;
    _rwResHeapFree(entry);
    return RWC_TRUE;
}

// FUN_003E1E10
void *_rwResourcesClose(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcResGlobals *g = RWC_RES;

    (void)offset;
    (void)size;
    RwResourcesEmptyArena();
    RWC_ALLOC_FREE(g->heap);
    g->heap = 0;
    RWC_RES_MODULE.numInstances--;
    return instance;
}

// FUN_003E1FF0
RwcResEntry *RwResourcesAllocateResEntry(void *owner, RwcResEntry **ownerRef, RwInt32 size, void (*destroy)(RwcResEntry *))
{
    RwcResGlobals *g = RWC_RES;
    RwcResEntry *entry = (RwcResEntry *)_rwResHeapAlloc(g->heap, (RwUInt32)size + sizeof(RwcResEntry));

    while (!entry) {
        RwcResEntry *victim;
        RwBool fromCurrent = RWC_FALSE;

        if (g->old->prev != g->old) {
            victim = (RwcResEntry *)g->old->prev;
        } else if (g->cur->prev != g->cur) {
            victim = (RwcResEntry *)g->cur->prev;
            fromCurrent = RWC_TRUE;
        } else {
            rwcReportError(1, RWC_ERR_ARENA);        /* everything was given back and it still does not fit */
            if (ownerRef)
                *ownerRef = 0;
            return 0;
        }
        if (fromCurrent)
            g->evicted += (RwUInt32)victim->size;
        RwResourcesFreeResEntry(victim);
        entry = (RwcResEntry *)_rwResHeapAlloc(g->heap, (RwUInt32)size + sizeof(RwcResEntry));
    }
    entry->link.next = g->cur->next;
    entry->link.prev = g->cur;
    g->cur->next->prev = &entry->link;
    g->cur->next = &entry->link;
    entry->size = size;
    entry->owner = owner;
    entry->ownerRef = ownerRef;
    entry->destroy = destroy;
    g->used += (RwUInt32)size;
    if (ownerRef)
        *ownerRef = entry;
    return entry;
}

// FUN_003E1F50
void _rwResourcesPurge(void)
{
    RwcResGlobals *g = RWC_RES;
    RwcResLink *swap;

    while (g->old->next != g->old) {      /* the old entries join the current list, then the lists trade places: everything is old */
        RwcResLink *e = g->old->next;

        e->next->prev = e->prev;
        e->prev->next = e->next;
        e->prev = g->cur->prev;
        e->next = g->cur;
        g->cur->prev->next = e;
        g->cur->prev = e;
    }
    swap = g->old;
    g->old = g->cur;
    g->cur = swap;
    g->evicted = 0;
}

// FUN_003E23E0
RwUInt32 RwResourcesGetArenaUsage(void)
{
    RwcResGlobals *g = RWC_RES;
    RwUInt32 total = g->evicted;       /* what the current list holds plus what was given back from it since the last purge */
    RwcResLink *e;

    for (e = g->cur->next; e != g->cur; e = e->next)
        total += (RwUInt32)((RwcResEntry *)e)->size;
    return total;
}

/* Gives every entry back: the first list's entries, then the second list's (the lists are joined end to start first, then the entries are
 * freed from the front until the second list's head is reached), then both lists are empty and the counts clear. */
// FUN_003E2430
RwBool RwResourcesEmptyArena(void)
{
    RwcResGlobals *g = RWC_RES;
    RwcResLink *first = &g->lists[0];
    RwcResLink *second = &g->lists[1];
    RwcResLink *e;

    if (first->next != first) {         /* with entries on the first list it is joined to the second */
        first->prev->next = second->next;
        second->next->prev = first->prev;
        e = first->next;
    } else {
        e = second->next;
    }
    while (e != second) {
        RwcResLink *next = e->next;

        RwResourcesFreeResEntry((RwcResEntry *)e);
        e = next;
    }
    rwcListInit(first);
    rwcListInit(second);
    g->evicted = 0;
    return RWC_TRUE;
}

/* Replaces the arena by one of another size (every entry is given back first). A size the allocator cannot give, or too small for a block, reports
 * and leaves the arena size 0. */
/* (the program's address 0x003E22C0 is forwarded to this function by the port's override) */
RwBool RwResourcesSetArenaSize(RwUInt32 size)
{
    RwcResGlobals *g;

    /* Before the module is open (a game sets the size between the engine's init and its start) the size only goes into the engine's arena size word, which the
     * open reads: the module's globals do not exist yet. Any other open count (-1 too) takes the open path. */
    if (RWC_RES_MODULE.numInstances == 0) {
        RWC_RES_ARENA_SIZE_WORD = size;
        return RWC_TRUE;
    }
    g = RWC_RES;
    RwResourcesEmptyArena();
    RWC_ALLOC_FREE(g->heap);
    g->arenaSize = 0;
    g->heap = RWC_ALLOC_MALLOC(size, 0x3040Bu);
    if (!g->heap) {
        rwcReportError(1, RWC_ERR_NOMEM);
        return RWC_FALSE;
    }
    g->arenaSize = size;      /* set before the heap is made: a heap that cannot be made (a size under 0x61) leaves the size, and the dangling block, in place */
    if (!_rwResHeapInit(g->heap, size)) {
        RWC_ALLOC_FREE(g->heap);
        rwcReportError(1, RWC_ERR_ARENA);
        return RWC_FALSE;
    }
    return RWC_TRUE;
}

RwUInt32 RwResourcesGetArenaSize(void)
{
    return RWC_RES->arenaSize;
}

/* An entry that was used again goes to the head of the current list. */
RwcResEntry *RwResourcesUseResEntry(RwcResEntry *entry)
{
    RwcResGlobals *g = RWC_RES;

    entry->link.next->prev = entry->link.prev;
    entry->link.prev->next = entry->link.next;
    entry->link.next = g->cur->next;
    entry->link.prev = g->cur;
    g->cur->next->prev = &entry->link;
    g->cur->next = &entry->link;
    return entry;
}
