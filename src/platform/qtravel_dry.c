/* The dry run of a field script procedure (include/p4pc/qtravel_dry.h): the script machine's opcodes on a stack of our own, against a world that only reads.
 * The file is FLW0 as the game's script loader reads it (src/Script/scrScriptProcess.c, scrTraceCode.c): a header with a table of blocks (procedures, labels, instructions,
 * messages, strings), 4-byte instructions of an opcode and a short operand. Every index is checked: a file a mod replaced must not take the game down. */
#include "p4pc/qtravel_dry.h"

#include <stdint.h>
#include <string.h>

enum {
    OP_PUSHI, OP_PUSHF, OP_PUSHIX, OP_PUSHIF, OP_PUSHREG, OP_POPIX, OP_POPFX, OP_PROC, OP_COMM, OP_END, OP_JMP, OP_CALL, OP_RUN, OP_GOTO,
    OP_ADD, OP_SUB, OP_MUL, OP_DIV, OP_MINUS, OP_NOT, OP_OR, OP_AND, OP_EQ, OP_NEQ, OP_S, OP_L, OP_SE, OP_LE, OP_IF, OP_PUSHS, OP_PUSHLIX, OP_PUSHLFX, OP_POPLIX, OP_POPLFX
};

/* What the dry run does with a script command. Every command that has no row here ends the run (QT_SCENE). */
enum {
    AS_READ,  /* asks the world; the answer is the command's result */
    AS_WRITE, /* a flag write: into this run's scratch flags */
    AS_PAST,  /* pictures, sound, windows and waits: stepped over, never run */
    AS_SAY,   /* a message */
    AS_ASK,   /* a choice */
    AS_FIELD, /* CHANGE_FIELD */
    AS_MAP,   /* CALL_LMAP */
    AS_SHOP,  /* a shop or a menu of its own */
    AS_PLACES, /* the town map's setup says which places it offers */
    AS_UNKEPT, /* writes something a trip could not repeat: fine only on the way into the dungeon */
    AS_DUNGEON, /* sends the party to a dungeon floor */
    AS_RUN     /* SCR_RUN: a door's opens a menu of its own; a field's own arrival script runs that procedure too */
};

static const struct Command {
    int id, pops, as;
} kCommands[] = {
    /* the readers */
    {7, 1, AS_READ}, {128, 0, AS_READ}, {129, 0, AS_READ}, {130, 0, AS_READ}, {131, 0, AS_READ}, {132, 4, AS_READ}, {10, 1, AS_READ},
    {193, 1, AS_READ}, {212, 1, AS_READ}, {371, 1, AS_READ}, {215, 0, AS_READ},
    /* GET_PHYSICAL_CONDITION, a day event's delivery due, a friend who could phone today, Aragaki's equipment count */
    {201, 1, AS_READ}, {331, 0, AS_READ}, {370, 0, AS_READ}, {464, 0, AS_READ},
    /* a social link's level (the Velvet Room's arrival) */
    {218, 1, AS_READ},
    /* SET_AUX_DATA and CHANGE_DUNGEON_FLOOR_AT_ENTRY: the dungeon's entrance (The Answer's lounge has one on the floor) */
    {277, 2, AS_UNKEPT}, {296, 2, AS_DUNGEON},
    /* flags */
    {8, 1, AS_WRITE}, {9, 1, AS_WRITE},
    /* stepped over: WAIT, FADE_IN/OUT/SYNC, sound cues, model and camera moves, the windows' open/close/values */
    {12, 1, AS_PAST}, {13, 1, AS_PAST}, {14, 2, AS_PAST}, {127, 0, AS_PAST}, {360, 2, AS_PAST}, {390, 1, AS_PAST}, {414, 3, AS_PAST},
    {137, 5, AS_PAST}, {233, 1, AS_PAST}, {121, 2, AS_PAST}, {216, 2, AS_PAST}, {311, 1, AS_PAST}, {312, 2, AS_PAST}, {486, 0, AS_PAST},
    {1, 0, AS_PAST}, {2, 0, AS_PAST}, {6, 1, AS_PAST}, {28, 3, AS_PAST}, {38, 1, AS_PAST}, {40, 2, AS_PAST}, {24, 1, AS_PAST}, {25, 1, AS_PAST}, {43, 0, AS_PAST},
    /* what a field sets up as you arrive: models and people placed, the camera, rumble and shake off */
    {136, 0, AS_PAST}, {146, 0, AS_PAST}, {185, 2, AS_PAST}, {217, 2, AS_PAST}, {313, 2, AS_PAST}, {314, 2, AS_PAST}, {357, 2, AS_PAST}, {358, 2, AS_PAST},
    /* the town map's own procedures: its little model, and leaving the map */
    {188, 1, AS_PAST}, {190, 0, AS_PAST}, {191, 0, AS_PAST}, {189, 6, AS_PLACES},
    /* results */
    {0, 1, AS_SAY}, {3, 1, AS_ASK}, {33, 4, AS_FIELD}, {119, 1, AS_MAP}, {23, 2, AS_RUN}, {42, 1, AS_SHOP},
};

#define STACK 28
#define STEPS 4000
#define LOCALS 128
#define GLOBAL_WRITES 64
#define FLAG_WRITES 32

typedef struct Script {
    const unsigned char *data;
    size_t size;
    const unsigned char *procs, *labels, *code;
    uint32_t nprocs, nlabels, ncode;
} Script;

static uint32_t u32(const unsigned char *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

/* The blocks of the file; 0 when it is not a script or a block leaves the file. */
static int load(const void *script, size_t size, Script *s)
{
    const unsigned char *d = script;
    uint32_t n, i;

    if (d == NULL || size < 0x20 || memcmp(d + 8, "FLW0", 4) != 0) return 0;
    memset(s, 0, sizeof *s);
    s->data = d;
    s->size = size;
    n = u32(d + 0x10);
    if (n > 16 || 0x20 + (size_t)n * 16 > size) return 0;
    for (i = 0; i < n; i++) {
        const unsigned char *e = d + 0x20 + i * 16;
        const uint32_t type = u32(e), each = u32(e + 4), count = u32(e + 8), off = u32(e + 12);

        if (off > size || (each != 0 && count > (size - off) / each)) return 0;
        if (type == 0 && each == 32) s->procs = d + off, s->nprocs = count;
        else if (type == 1 && each == 32) s->labels = d + off, s->nlabels = count;
        else if (type == 2 && each == 4) s->code = d + off, s->ncode = count;
    }
    return s->procs != NULL && s->code != NULL;
}

int qt_proc(const void *script, size_t size, const char *name)
{
    Script s;
    size_t len = strlen(name);
    uint32_t i;

    if (!load(script, size, &s) || len >= 24) return -1;
    for (i = 0; i < s.nprocs; i++)
        if (memcmp(s.procs + i * 32, name, len + 1) == 0) return (int)i;
    return -1;
}

typedef struct Run {
    Script s;
    const QtWorld *world;
    QtDry *out;
    int32_t stack[STACK];
    unsigned char kind[STACK]; /* what a slot holds: AN_INT, A_RETURN (where a CALL came from) or A_FLOAT (a command's argument, never computed with) */
    int sp;
    int32_t reg;
    int32_t local[LOCALS];
    int nglobal, globalIndex[GLOBAL_WRITES];
    int32_t globalValue[GLOBAL_WRITES];
    int nflag, flagId[FLAG_WRITES], flagValue[FLAG_WRITES];
    int bad;
} Run;

enum { AN_INT, A_RETURN, A_FLOAT };

static void push(Run *r, int32_t v)
{
    if (r->sp >= STACK) {
        r->bad = 1;
        return;
    }
    r->kind[r->sp] = AN_INT;
    r->stack[r->sp++] = v;
}

/* An integer off the stack: what arithmetic and branches take. */
static int32_t pop(Run *r)
{
    if (r->sp <= 0 || r->kind[r->sp - 1] != AN_INT) {
        r->bad = 1;
        return 0;
    }
    return r->stack[--r->sp];
}

static int32_t readGlobal(Run *r, int index)
{
    int i;

    for (i = r->nglobal - 1; i >= 0; i--)
        if (r->globalIndex[i] == index) return r->globalValue[i];
    return r->world->global(r->world->ctx, index);
}

static void writeGlobal(Run *r, int index, int32_t value)
{
    int i;

    for (i = 0; i < r->nglobal; i++)
        if (r->globalIndex[i] == index) {
            r->globalValue[i] = value;
            return;
        }
    if (r->nglobal >= GLOBAL_WRITES) {
        r->bad = 1;
        return;
    }
    r->globalIndex[r->nglobal] = index;
    r->globalValue[r->nglobal++] = value;
}

static int readFlag(Run *r, int id)
{
    int i;

    for (i = r->nflag - 1; i >= 0; i--)
        if (r->flagId[i] == id) return r->flagValue[i];
    return r->world->flag(r->world->ctx, id) != 0;
}

static void writeFlag(Run *r, int id, int value)
{
    if (r->nflag >= FLAG_WRITES) {
        r->bad = 1;
        return;
    }
    r->flagId[r->nflag] = id;
    r->flagValue[r->nflag++] = value;
    if (r->out->nwrites >= QT_MAX_WRITES) {
        r->bad = 1; /* more than we can repeat on the way: not offered */
        return;
    }
    r->out->writeFlag[r->out->nwrites] = id;
    r->out->writeValue[r->out->nwrites++] = value;
}

/* The i-th parameter of a command: the last one pushed is the first (scrGetIntPara). */
static int32_t par(Run *r, int i)
{
    return r->sp - 1 - i >= 0 ? r->stack[r->sp - 1 - i] : 0;
}

static int32_t read(Run *r, int id)
{
    const QtWorld *w = r->world;

    switch (id) {
    case 7: return readFlag(r, par(r, 0));
    case 128: return w->month(w->ctx);
    case 129: return w->day(w->ctx);
    case 130: return w->weekDay(w->ctx);
    case 131: return w->time(w->ctx);
    case 132: return w->dateInRange(w->ctx, par(r, 0), par(r, 1), par(r, 2), par(r, 3)) != 0;
    case 10: return 0; /* RAND: no number is drawn; the scripts use it to vary what is said */
    case 193: return w->hp(w->ctx, par(r, 0));
    case 212: return w->partyId(w->ctx, par(r, 0));
    case 371: return w->followerInBattle(w->ctx, par(r, 0));
    case 215: return w->phase;
    default: return w->other(w->ctx, id, id == 201 || id == 218 ? par(r, 0) : 0);
    }
}

static const struct Command *command(int id)
{
    size_t i;

    for (i = 0; i < sizeof kCommands / sizeof kCommands[0]; i++)
        if (kCommands[i].id == id) return &kCommands[i];
    return NULL;
}

/* The run is over with `verdict`, unless an earlier step already made it something stronger. */
static void result(QtDry *out, int verdict)
{
    if (out->verdict == QT_CLOSED || verdict == QT_SCENE) out->verdict = verdict;
}

static int runDry(const void *script, size_t size, int proc, const QtWorld *world, QtDry *out, int *unkept)
{
    Run r;
    uint32_t pc;
    int steps;

    memset(out, 0, sizeof *out);
    out->stopCommand = -1;
    memset(&r, 0, sizeof r);
    r.world = world;
    r.out = out;
    if (!load(script, size, &r.s) || proc < 0 || (uint32_t)proc >= r.s.nprocs) {
        out->verdict = QT_SCENE;
        return -1;
    }
    pc = u32(r.s.procs + proc * 32 + 24);
    for (steps = 0; steps < STEPS; steps++) {
        const unsigned char *ins;
        int op, arg;

        if (pc >= r.s.ncode || r.bad) break;
        ins = r.s.code + pc * 4;
        op = ins[0] | ins[1] << 8;
        arg = (int16_t)(ins[2] | ins[3] << 8);
        switch (op) {
        case OP_PUSHI:
            if (pc + 1 >= r.s.ncode) r.bad = 1;
            else push(&r, (int32_t)u32(ins + 4));
            pc += 2;
            continue;
        case OP_PUSHF: /* the float is in the next word; only the pictures' commands take one */
            if (pc + 1 >= r.s.ncode) r.bad = 1;
            else {
                push(&r, (int32_t)u32(ins + 4));
                if (!r.bad) r.kind[r.sp - 1] = A_FLOAT;
            }
            pc += 2;
            continue;
        case OP_PUSHS: push(&r, arg); break;
        case OP_PUSHIX: push(&r, readGlobal(&r, arg)); break;
        case OP_PUSHLIX:
            if (arg < 0 || arg >= LOCALS) r.bad = 1;
            else push(&r, r.local[arg]);
            break;
        case OP_PUSHREG: push(&r, r.reg); break;
        case OP_POPIX: writeGlobal(&r, arg, pop(&r)); break;
        case OP_POPLIX:
            if (arg < 0 || arg >= LOCALS) r.bad = 1;
            else r.local[arg] = pop(&r);
            break;
        case OP_PROC: break;
        case OP_ADD: case OP_SUB: case OP_MUL: case OP_DIV: case OP_OR: case OP_AND: case OP_EQ: case OP_NEQ: case OP_S: case OP_L: case OP_SE: case OP_LE: {
            /* the left operand is on top (scrOperation) */
            const int32_t a = pop(&r), b = pop(&r);

            switch (op) {
            case OP_ADD: push(&r, (int32_t)((uint32_t)a + (uint32_t)b)); break;
            case OP_SUB: push(&r, (int32_t)((uint32_t)a - (uint32_t)b)); break;
            case OP_MUL: push(&r, (int32_t)((uint32_t)a * (uint32_t)b)); break;
            case OP_DIV:
                if (b == 0 || (a == INT32_MIN && b == -1)) r.bad = 1;
                else push(&r, a / b);
                break;
            case OP_OR: push(&r, a != 0 || b != 0); break;
            case OP_AND: push(&r, a != 0 && b != 0); break;
            case OP_EQ: push(&r, a == b); break;
            case OP_NEQ: push(&r, a != b); break;
            case OP_S: push(&r, a < b); break;
            case OP_L: push(&r, a > b); break;
            case OP_SE: push(&r, a <= b); break;
            default: push(&r, a >= b); break;
            }
            break;
        }
        case OP_MINUS: push(&r, (int32_t)(0u - (uint32_t)pop(&r))); break;
        case OP_NOT: push(&r, pop(&r) == 0); break;
        case OP_IF:
            if (pop(&r) == 0) {
                if (arg < 0 || (uint32_t)arg >= r.s.nlabels) r.bad = 1;
                else pc = u32(r.s.labels + arg * 32 + 24);
                continue;
            }
            break;
        case OP_GOTO:
            if (arg < 0 || (uint32_t)arg >= r.s.nlabels) r.bad = 1;
            else pc = u32(r.s.labels + arg * 32 + 24);
            continue;
        case OP_JMP:
        case OP_CALL:
            if (arg < 0 || (uint32_t)arg >= r.s.nprocs) {
                r.bad = 1;
                break;
            }
            if (op == OP_CALL) {
                push(&r, (int32_t)pc);
                if (!r.bad) r.kind[r.sp - 1] = A_RETURN;
            }
            pc = u32(r.s.procs + arg * 32 + 24);
            continue;
        case OP_END:
            if (r.sp == 0) return 0; /* the script is over: the verdict stands */
            if (r.kind[r.sp - 1] != A_RETURN) r.bad = 1;
            else pc = (uint32_t)r.stack[--r.sp];
            break;
        case OP_COMM: {
            const struct Command *c = command(arg);

            if (c == NULL || c->pops > r.sp) {
                out->stopCommand = arg;
                result(out, QT_SCENE);
                return 0;
            }
            switch (c->as) {
            case AS_READ: r.reg = read(&r, c->id); break;
            case AS_WRITE: writeFlag(&r, par(&r, 0), c->id == 8); break;
            case AS_PAST: break;
            case AS_SAY: out->said = 1; break;
            case AS_ASK:
                result(out, QT_ASK);
                return 0;
            case AS_FIELD:
                if (out->verdict == QT_CLOSED) {
                    int i;

                    for (i = 0; i < 4; i++) out->args[i] = par(&r, i);
                }
                result(out, QT_FIELD);
                break;
            case AS_MAP:
                if (out->verdict == QT_CLOSED) out->args[0] = par(&r, 0);
                result(out, QT_MAP);
                break;
            case AS_SHOP: result(out, QT_SHOP); break;
            case AS_UNKEPT: *unkept = 1; break;
            case AS_DUNGEON: result(out, QT_DUNGEON); break;
            case AS_RUN:
                if (world->phase < 0) {
                    result(out, QT_SHOP);
                    r.reg = 0;
                    break;
                } else {
                    const int32_t next = par(&r, 0);

                    if (next < 0 || (uint32_t)next >= r.s.nprocs) {
                        r.bad = 1;
                        break;
                    }
                    r.sp -= c->pops;
                    r.reg = 0;
                    push(&r, (int32_t)pc);
                    if (!r.bad) r.kind[r.sp - 1] = A_RETURN;
                    pc = u32(r.s.procs + next * 32 + 24);
                    continue;
                }
            case AS_PLACES: {
                int i;

                for (i = 0; i < 6; i++) out->places[i] = par(&r, i);
                out->hasPlaces = 1;
                break;
            }
            }
            r.sp -= c->pops;
            break;
        }
        default: /* RUN, PUSHIF, PUSHLFX: no door uses them */
            r.bad = 1;
            break;
        }
        pc++;
    }
    out->verdict = QT_SCENE;
    return -1;
}

int qt_dry(const void *script, size_t size, int proc, const QtWorld *world, QtDry *out)
{
    int unkept = 0;
    const int done = runDry(script, size, proc, world, out, &unkept);

    if (unkept && out->verdict != QT_DUNGEON && out->verdict != QT_SCENE) {
        out->verdict = QT_SCENE;
        out->stopCommand = 277;
    }
    return done;
}
