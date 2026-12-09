/* SPDX-License-Identifier: MIT */
/* Persona 4 (SLUS_217.82) binding of the RenderWare clean layer: where this program keeps the engine's globals.
 * Interoperability facts (data addresses, recorded as numbers); the build gives each name its address (the decomp's
 * D_<address> data symbols). Another game provides bind/<game>.h with the same RWC_* names (docs/rw_clean.md,
 * "Binding a game"). Included by rwc.h after RwcModuleInfo and the allocator slot types are declared. */
#ifndef RWC_BIND_P4_H
#define RWC_BIND_P4_H

/* The engine's globals block (RwEngineInstance, 0x008872E0). */
extern RwUInt8 D_008872E0[];
#define RWC_ENGINE_BLOCK D_008872E0

/* The engine's allocator slots (0x008873E8..0x008873FC): malloc, free, realloc, calloc, then the free-list allocate and free entries. */
#ifdef RWC_PLCORE      /* the plcore sources define RWC_PLCORE before rwc.h: the math units' declarations (and their census rows) stay as they were */
extern RwcMallocFn D_008873E8;
extern RwcFreeFn D_008873EC;
extern RwcReallocFn D_008873F0;
extern RwcCallocFn D_008873F4;
#define RWC_ALLOC_MALLOC D_008873E8
#define RWC_ALLOC_FREE D_008873EC
#define RWC_ALLOC_REALLOC D_008873F0
#define RWC_ALLOC_CALLOC D_008873F4
#endif
extern RwcFreeListAllocFn D_008873F8;
extern RwcFreeListFreeFn D_008873FC;
#define RWC_ALLOC_FREELIST_ALLOC D_008873F8
#define RWC_ALLOC_FREELIST_FREE D_008873FC

/* Module bookkeeping records (gp-relative words): vector 0x00764890, matrix 0x00764858; the colour module's
 * instance count 0x0076484C; the matrix free list's descriptor 0x008871C0. */
extern RwcModuleInfo D_00764890;
extern RwcModuleInfo D_00764858;
extern RwInt32 D_0076484C;
extern RwUInt8 D_008871C0[];
#define RWC_VECTOR_MODULE D_00764890
#define RWC_MATRIX_MODULE D_00764858
#define RWC_COLOR_INSTANCES D_0076484C
#define RWC_MATRIX_FREELIST_DESC D_008871C0

#ifdef RWC_PLCORE
/* The error module's bookkeeping record (0x00764850), the engine's list of every free list (0x00764868: head link) and the free list
 * the descriptors come from (0x008871F0). */
extern RwcModuleInfo D_00764850;
extern RwUInt8 D_00764868[];
extern RwUInt8 D_008871F0[];
extern RwInt32 D_00764860;
extern RwcModuleInfo D_00764870;
extern RwUInt32 D_00887408;
extern RwUInt32 D_00764864;
#define RWC_ERROR_MODULE D_00764850
#define RWC_FREELIST_LINKS_ADDR D_00764868
#define RWC_FREELIST_DESCRIPTORS D_008871F0
/* The memory module's open flag (0x00764860) and the word holding the descriptors' free list (0x00764864). */
#define RWC_MEMORY_OPEN D_00764860
/* The resource module's record (0x00764870) and the engine's resource arena size word (0x00887408, the engine block + 0x128). */
#define RWC_RES_MODULE D_00764870
#define RWC_RES_ARENA_SIZE_WORD D_00887408
#define RWC_MEMORY_DESCRIPTORS_WORD D_00764864
/* The stream module's bookkeeping record (0x00764878) and its free list's descriptor (0x00887220). */
extern RwcModuleInfo D_00764878;
extern RwUInt8 D_00887220[];
#define RWC_STREAM_MODULE D_00764878
#define RWC_STREAM_FREELIST_DESC D_00887220
/* The plugin registry module: the word holding its entries' free list (0x00764888), the descriptor that list is created in place at (0x00887250) and the
 * engine's "open" word (0x007648A8, set by the engine's open: plugins can only be added while it is 0). */
extern void *D_00764888;
extern RwUInt8 D_00887250[];
extern RwInt32 D_007648A8;
extern RwInt32 D_00763C68[];
#define RWC_PLUGIN_FREELIST_WORD D_00764888
#define RWC_PLUGIN_FREELIST_DESC D_00887250
#define RWC_ENGINE_OPENED D_007648A8
/* The registry's entries' free list parameters (0x00763C68: entries per block, blocks to preallocate; initial data 0x40 and 1). */
#define RWC_PLUGIN_LIST_PARAMS D_00763C68
#endif

#endif
