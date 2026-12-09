/* SPDX-License-Identifier: MIT */
/* p3 binding of the RenderWare clean layer: where this program keeps the engine's globals.
 * Addresses in comments are the Persona 4 reference ids; the D_ names carry this game's.
 * Interoperability facts (data addresses, recorded as numbers); the build gives each name its address (the decomp's
 * D_<address> data symbols). Another game provides bind/<game>.h with the same RWC_* names (docs/rw_clean.md,
 * "Binding a game"). Included by rwc.h after RwcModuleInfo and the allocator slot types are declared. */
#ifndef RWC_BIND_P3_H
#define RWC_BIND_P3_H

/* The engine's globals block (RwEngineInstance, 0x008872E0). */
extern RwUInt8 D_00960070[];
#define RWC_ENGINE_BLOCK D_00960070

/* The engine's allocator slots (0x008873E8..0x008873FC): malloc, free, realloc, calloc, then the free-list allocate and free entries. */
#ifdef RWC_PLCORE      /* the plcore sources define RWC_PLCORE before rwc.h: the math units' declarations (and their census rows) stay as they were */
extern RwcMallocFn D_00960178;
extern RwcFreeFn D_0096017C;
extern RwcReallocFn D_00960180;
extern RwcCallocFn D_00960184;
#define RWC_ALLOC_MALLOC D_00960178
#define RWC_ALLOC_FREE D_0096017C
#define RWC_ALLOC_REALLOC D_00960180
#define RWC_ALLOC_CALLOC D_00960184
#endif
extern RwcFreeListAllocFn D_00960188;
extern RwcFreeListFreeFn D_0096018C;
#define RWC_ALLOC_FREELIST_ALLOC D_00960188
#define RWC_ALLOC_FREELIST_FREE D_0096018C

/* Module bookkeeping records (gp-relative words): vector 0x00764890, matrix 0x00764858; the colour module's
 * instance count 0x0076484C; the matrix free list's descriptor 0x008871C0. */
extern RwcModuleInfo D_007CE910;
extern RwcModuleInfo D_007CE8D8;
extern RwInt32 D_007CE7F4;
extern RwUInt8 D_0095FF50[];
#define RWC_VECTOR_MODULE D_007CE910
#define RWC_MATRIX_MODULE D_007CE8D8
#define RWC_COLOR_INSTANCES D_007CE7F4
#define RWC_MATRIX_FREELIST_DESC D_0095FF50

#ifdef RWC_PLCORE
/* The error module's bookkeeping record (0x00764850), the engine's list of every free list (0x00764868: head link) and the free list
 * the descriptors come from (0x008871F0). */
extern RwcModuleInfo D_007CE8D0;
extern RwUInt8 D_007CE8E8[];
extern RwUInt8 D_0095FF80[];
extern RwInt32 D_007CE8E0;
extern RwcModuleInfo D_007CE8F0;
extern RwUInt32 D_00960198;
extern RwUInt32 D_007CE8E4;
#define RWC_ERROR_MODULE D_007CE8D0
#define RWC_FREELIST_LINKS_ADDR D_007CE8E8
#define RWC_FREELIST_DESCRIPTORS D_0095FF80
/* The memory module's open flag (0x00764860) and the word holding the descriptors' free list (0x00764864). */
#define RWC_MEMORY_OPEN D_007CE8E0
/* The resource module's record (0x00764870) and the engine's resource arena size word (0x00887408, the engine block + 0x128). */
#define RWC_RES_MODULE D_007CE8F0
#define RWC_RES_ARENA_SIZE_WORD D_00960198
#define RWC_MEMORY_DESCRIPTORS_WORD D_007CE8E4
/* The stream module's bookkeeping record (0x00764878) and its free list's descriptor (0x00887220). */
extern RwcModuleInfo D_007CE8F8;
extern RwUInt8 D_0095FFB0[];
#define RWC_STREAM_MODULE D_007CE8F8
#define RWC_STREAM_FREELIST_DESC D_0095FFB0
/* The plugin registry module: the word holding its entries' free list (0x00764888), the descriptor that list is created in place at (0x00887250) and the
 * engine's "open" word (0x007648A8, set by the engine's open: plugins can only be added while it is 0). */
extern void *D_007CE908;
extern RwUInt8 D_0095FFE0[];
extern RwInt32 D_007CE928;
extern RwInt32 D_007CDD50[];
#define RWC_PLUGIN_FREELIST_WORD D_007CE908
#define RWC_PLUGIN_FREELIST_DESC D_0095FFE0
#define RWC_ENGINE_OPENED D_007CE928
/* The registry's entries' free list parameters (0x00763C68: entries per block, blocks to preallocate; initial data 0x40 and 1). */
#define RWC_PLUGIN_LIST_PARAMS D_007CDD50
#endif

#endif
