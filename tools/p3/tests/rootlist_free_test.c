/* See rootlist_free_test.py. The game's sequence manager (nmSequence.c, nmlist.c), the root menu's test of its list node (fclCombine.c) and the fusion
 * effect's pool (fclCombineEffect.c) are real;
 * the heap is here: a freed block is filled, as P4PC_HEAP_CHECK fills it, and never given out again. */
#include "nmSequence.h"
#include "Event/Fcl/fclCombineTypes.h"
#include "rw/rwcore.h"
#include "Yajima/y_misc_internal.h"

int printf(const char *, ...);
void *calloc(unsigned, unsigned);
void exit(int);

typedef struct { unsigned size, pad[3]; } Block;
static void *sFreed[64];
static int sFrees;
static void give(void *p)
{
    unsigned i, n;
    if (p == 0) return;
    if (sFrees < 64) sFreed[sFrees++] = p;
    n = ((Block *)p - 1)->size;
    for (i = 0; i < n; i++) ((unsigned char *)p)[i] = 0xDD;
}
static void *take(RwUInt32 n, RwUInt32 hint)
{
    Block *b = calloc(1, sizeof *b + n);
    (void)hint;
    b->size = n;
    return b + 1;
}
RwGlobals rwGlobals;
void K_Assert(const char *f, s32 l) { printf("assert %s:%d\n", f, l); exit(3); }
void K_AbortStub(const char *f, s32 l) { K_Assert(f, l); }

NmContext *gFclCombineContext;   /* fclCombine.c's: only its function is built here */
s32 fclCombineRootListIsDone(FclListRef *list);
void **nmSeqNodeGetWorkSlot(NmNode *node);
NmContext *nmSeqAllocContext(NmHandlerCallback handler, s32 extraSize);
NmNode *nmSeqCreateNode(NmContext *ctx, u32 id, const NmNodeDesc *desc, u16 delayFrames, u16 lingerFrames);
u32 nmSeqUpdate(NmContext *ctx);

FclCmbEffPool *fclCmbEffPoolCreate(void);
void fclCmbEffPoolDestroy(FclCmbEffPool *pool);
void fclCmbEffItemCreateCallback(void) { }
void fclCmbEffItemDestroyCallback(void) { }

static int sClosed;
static u32 nothing(void) { return 0; }
static void *noStep(void) { return 0; }
static void *listStep(void) { return sClosed ? (void *)noStep : 0; }

static void want(const char *when, FclListRef *list, s32 done)
{
    s32 got = fclCombineRootListIsDone(list);
    if (got != done) { printf("%s: done=%d, wanted %d\n", when, got, done); exit(1); }
    printf("%s: done=%d\n", when, got);
}

int main(void)
{
    NmNodeDesc desc = { { 0 }, sizeof(FclCombineRootListWork), "rootlist" };
    FclListRef *list;

    rwGlobals.memFuncs.RwMalloc = take;
    rwGlobals.memFuncs.RwFree = give;
    desc.params[0] = (u32)nothing;
    desc.params[1] = (u32)nothing;
    desc.params[2] = (u32)listStep;
    desc.params[3] = (u32)nothing;
    gFclCombineContext = nmSeqAllocContext((NmHandlerCallback)nothing, 0);
    /* as fclCombineRootListStart makes it: id 1, no delay, no linger */
    list = (FclListRef *)nmSeqNodeGetWorkSlot(nmSeqCreateNode(gFclCombineContext, 1, &desc, 0, 0));
    want("made", list, 0);
    nmSeqUpdate(gFclCombineContext);
    want("running", list, 0);
    sClosed = 1;
    nmSeqUpdate(gFclCombineContext);
    want("finished", list, 0);
    nmSeqUpdate(gFclCombineContext);
    want("freed", list, 1);
    want("none", 0, 1);
    {
        FclCmbEffPool *pool = fclCmbEffPoolCreate();
        void *self = pool->self, *cmds = pool->cmds;
        int before = sFrees;
        fclCmbEffPoolDestroy(pool);
        if (sFrees != before + 2 || sFreed[before] != self || sFreed[before + 1] != cmds) { printf("effect pool: not both contexts freed\n"); return 1; }
        printf("effect pool: both contexts freed\n");
    }
    return 0;
}
