/* SPDX-License-Identifier: MIT */
/* Izanagi RenderWare clean layer: the error module (docs/rw_clean.md, plcore-error).
 *
 * The engine keeps the last reported error as two words in the error module's globals (plugin id, then the code). Opening
 * the module records where those words sit and stores "no error" (plugin 0, code 0x80000000); the program reports an
 * error with RwErrorSet and reads it back with RwErrorGet. _rwerror, which the program calls to build the code it hands
 * to RwErrorSet, returns its first argument as given (the retail build formats nothing). RwErrorSet records the plugin id
 * only for a code without the top bit; a core code (top bit set) leaves the previous plugin id. The first error stays: RwErrorSet
 * keeps nothing while an earlier one is held, and RwErrorGet returns the held error and clears it (found by the stream scenarios:
 * a random single call from the cleared state cannot tell). */
#define RWC_PLCORE 1
#include "rwc.h"

typedef struct RwcErrorGlobals {
    RwError last;
} RwcErrorGlobals;

#define RWC_ERROR RWC_MODULE_GLOBALS(RwcErrorGlobals, RWC_ERROR_MODULE)

#define RWC_ERR_NONE 0x80000000

// FUN_003DF480
void *_rwErrorOpen(void *instance, RwInt32 offset, RwInt32 size)
{
    RwcErrorGlobals *g;

    (void)size;
    RWC_ERROR_MODULE.globalsOffset = offset;
    g = RWC_ERROR;
    g->last.pluginID = 0;
    g->last.errorCode = (RwInt32)RWC_ERR_NONE;
    RWC_ERROR_MODULE.numInstances++;
    return instance;
}

// FUN_003DF4B0
void *_rwErrorClose(void *instance, RwInt32 offset, RwInt32 size)
{
    (void)offset;
    (void)size;
    RWC_ERROR_MODULE.numInstances--;
    return instance;
}

// FUN_003DF4D0
RwError *RwErrorSet(RwError *code)
{
    RwcErrorGlobals *g = RWC_ERROR;

    /* The first error stays until it is read: a report is kept only while the module holds "no error" (plugin 0, code 0x80000000). */
    if (g->last.pluginID == 0 && g->last.errorCode == (RwInt32)RWC_ERR_NONE) {
        if (code->errorCode >= 0)     /* a code with the top bit set is a core error: only the code is recorded (recorded from the retail program) */
            g->last.pluginID = code->pluginID;
        g->last.errorCode = code->errorCode;
    }
    return code;
}

// FUN_003DF550
RwError *RwErrorGet(RwError *code)
{
    RwcErrorGlobals *g = RWC_ERROR;

    code->pluginID = g->last.pluginID;
    code->errorCode = g->last.errorCode;
    g->last.pluginID = 0;               /* reading takes the error: the module holds "no error" again */
    g->last.errorCode = (RwInt32)RWC_ERR_NONE;
    return code;
}

// FUN_003DF590
RwInt32 _rwerror(RwInt32 code, ...)
{
    return code;
}
