/* Host test of Quick travel's rules (src/platform/qtravel_dry.c, qtravel.c), with no game and no disc: scripts and field packs made here.
 *
 *   cc -Iinclude tools/p3/tests/qtravel_test.c src/platform/qtravel.c src/platform/qtravel_dry.c -o t && ./t
 *
 * A dry run has no way to the game but the QtWorld, which only reads; the test keeps a copy of the world and checks after every run that it is what it was. It checks that
 * a command not on the lists ends the run, that writes stay in the run's own scratch, and that the walk offers only what open doors lead to. */
#include "p4pc/qtravel.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures;
#define CHECK(x) ((x) ? (void)0 : (void)(failures++, fprintf(stderr, "qtravel_test:%d: %s\n", __LINE__, #x)))

/* ---- the world ---- */

static struct World {
    int flags[4096], globals[256], month, day, time, draws;
} sWorld, sBefore;

static int wFlag(void *c, int id) { return id >= 0 && id < 4096 ? sWorld.flags[id] : 0; }
static int wMonth(void *c) { return sWorld.month; }
static int wDay(void *c) { return sWorld.day; }
static int wWeekDay(void *c) { return 2; }
static int wTime(void *c) { return sWorld.time; }
static int wRange(void *c, int sm, int sd, int em, int ed) { return sWorld.month >= sm && sWorld.month <= em; }
static int wParty(void *c, int slot) { return slot == 0 ? 2 : 0; }
static int wHp(void *c, int m) { return 50; }
static int wFollow(void *c, int f) { return 0; }
static int wGlobal(void *c, int i) { return i >= 0 && i < 256 ? sWorld.globals[i] : 0; }
static int wOther(void *c, int command, int arg) { return command == 201 ? 3 : 0; }

static QtWorld world(void)
{
    QtWorld w = {NULL, wFlag, wMonth, wDay, wWeekDay, wTime, wRange, wParty, wHp, wFollow, wGlobal, wOther, -1};

    return w;
}

/* ---- scripts ---- */

enum { PUSHI = 0, PUSHF = 1, PUSHREG = 4, PROC = 7, COMM = 8, END = 9, CALL = 11, GOTO = 13, ADD = 14, EQ = 22, IF = 28, PUSHS = 29, PUSHLIX = 30, POPLIX = 32 };

typedef struct Asm {
    uint32_t code[256];
    int ncode, nprocs, nlabels;
    struct { char name[24]; uint32_t pc; } procs[40], labels[40];
    unsigned char file[8192];
    size_t size;
} Asm;

static void put(Asm *a, int op, int arg)
{
    a->code[a->ncode++] = (uint32_t)op | (uint32_t)(uint16_t)arg << 16;
}

static void proc(Asm *a, const char *name)
{
    strncpy(a->procs[a->nprocs].name, name, 23);
    a->procs[a->nprocs++].pc = a->ncode;
    put(a, PROC, 0);
}

/* push a number (the two forms the game's scripts use) */
static void num(Asm *a, int v)
{
    if (v >= 0 && v < 0x7fff) put(a, PUSHS, v);
    else {
        put(a, PUSHI, 0);
        a->code[a->ncode++] = (uint32_t)v;
    }
}

/* a command with its arguments, the first of them pushed last */
static void cmd(Asm *a, int id, int n, const int *args)
{
    while (n-- > 0) num(a, args[n]);
    put(a, COMM, id);
}
#define CMD(a, id, ...) cmd(a, id, (int)(sizeof((int[]){__VA_ARGS__}) / sizeof(int)), (int[]){__VA_ARGS__})
#define CMD0(a, id) cmd(a, id, 0, NULL)

static void le32(unsigned char *p, uint32_t v)
{
    p[0] = v, p[1] = v >> 8, p[2] = v >> 16, p[3] = v >> 24;
}

static void finish(Asm *a)
{
    const int blocks[3][3] = {{0, 32, a->nprocs}, {1, 32, a->nlabels}, {2, 4, a->ncode}};
    size_t off = 0x20 + 3 * 16;
    int i, k;

    memset(a->file, 0, sizeof a->file);
    memcpy(a->file + 8, "FLW0", 4);
    le32(a->file + 0x10, 3);
    for (i = 0; i < 3; i++) {
        le32(a->file + 0x20 + i * 16, blocks[i][0]);
        le32(a->file + 0x24 + i * 16, blocks[i][1]);
        le32(a->file + 0x28 + i * 16, blocks[i][2]);
        le32(a->file + 0x2c + i * 16, (uint32_t)off);
        for (k = 0; k < blocks[i][2]; k++, off += blocks[i][1]) {
            if (i == 2) le32(a->file + off, a->code[k]);
            else {
                memcpy(a->file + off, i == 0 ? a->procs[k].name : a->labels[k].name, 24);
                le32(a->file + off + 24, i == 0 ? a->procs[k].pc : a->labels[k].pc);
            }
        }
    }
    a->size = off;
}

static QtDry dry(Asm *a, int procedure, int phase)
{
    QtWorld w = world();
    QtDry out;

    w.phase = phase;
    sBefore = sWorld;
    qt_dry(a->file, a->size, procedure, &w, &out);
    CHECK(memcmp(&sBefore, &sWorld, sizeof sWorld) == 0);
    return out;
}

static void testDry(void)
{
    static Asm a;
    QtDry v;
    int i;

    memset(&sWorld, 0, sizeof sWorld);
    sWorld.month = 5, sWorld.day = 10, sWorld.time = 5;
    proc(&a, "plain"), put(&a, END, 0); /* 0 */
    proc(&a, "say"), CMD(&a, 0, 12), put(&a, END, 0); /* 1 */
    proc(&a, "unknown"), CMD(&a, 118, 318), put(&a, END, 0); /* 2: CALL_EVENT */
    proc(&a, "writes"), CMD(&a, 8, 100), CMD(&a, 9, 101), CMD(&a, 7, 100), put(&a, PUSHREG, 0), num(&a, 0), put(&a, EQ, 0); /* 3 */
    a.labels[a.nlabels++].pc = 0;
    put(&a, IF, 0), CMD(&a, 33, 7, 2, 0, 0), put(&a, END, 0);
    a.labels[0].pc = a.ncode;
    CMD(&a, 33, 6, 1, 4, 0), put(&a, END, 0);
    proc(&a, "rand"), CMD(&a, 10, 499), put(&a, END, 0); /* 4 */
    proc(&a, "float"), put(&a, PUSHF, 0), a.code[a.ncode++] = 0x3f000000u, num(&a, 0), num(&a, 1), num(&a, 1), num(&a, 10241), put(&a, COMM, 137), put(&a, END, 0); /* 5 */
    proc(&a, "floatAdd"), put(&a, PUSHF, 0), a.code[a.ncode++] = 0x3f000000u, num(&a, 1), put(&a, ADD, 0), put(&a, END, 0); /* 6 */
    proc(&a, "loop"); /* 7 */
    a.labels[a.nlabels].pc = a.ncode;
    put(&a, GOTO, a.nlabels++);
    proc(&a, "under"), put(&a, COMM, 33), put(&a, END, 0); /* 8: a command with an empty stack */
    proc(&a, "shop"), CMD(&a, 23, 0, 48), CMD(&a, 25, 0), put(&a, END, 0); /* 9 */
    proc(&a, "map"), put(&a, CALL, 11), put(&a, END, 0); /* 10 */
    proc(&a, "call_lmap"), CMD(&a, 8, 3091), CMD(&a, 14, 0, 1), CMD0(&a, 127), CMD(&a, 119, 1), put(&a, END, 0); /* 11 */
    proc(&a, "ask"), CMD(&a, 3, 4), CMD(&a, 33, 7, 1, 0, 0), put(&a, END, 0); /* 12 */
    proc(&a, "runsave"), CMD0(&a, 399), put(&a, END, 0); /* 13 */
    proc(&a, "condition"), CMD(&a, 201, 1), put(&a, END, 0); /* 14 */
    proc(&a, "dungeon"), CMD(&a, 277, 0, 1), CMD(&a, 296, 0, 1), put(&a, END, 0); /* 15 */
    proc(&a, "auxOnly"), CMD(&a, 277, 0, 1), put(&a, END, 0); /* 16 */
    proc(&a, "auxThenField"), CMD(&a, 277, 0, 1), CMD(&a, 33, 7, 1, 0, 0), put(&a, END, 0); /* 17 */
    finish(&a);

    CHECK(qt_proc(a.file, a.size, "call_lmap") == 11 && qt_proc(a.file, a.size, "none") == -1);
    v = dry(&a, 0, -1), CHECK(v.verdict == QT_CLOSED && !v.said);
    v = dry(&a, 1, -1), CHECK(v.verdict == QT_CLOSED && v.said);
    v = dry(&a, 2, -1), CHECK(v.verdict == QT_SCENE && v.stopCommand == 118);
    v = dry(&a, 3, -1); /* the flag it set is what it reads back, and nothing of it reaches the world */
    CHECK(v.verdict == QT_FIELD && v.args[0] == 6 && v.args[1] == 1 && v.nwrites == 2 && v.writeFlag[0] == 100 && v.writeValue[0] == 1 && v.writeFlag[1] == 101 && v.writeValue[1] == 0);
    CHECK(sWorld.flags[100] == 0);
    v = dry(&a, 4, -1), CHECK(v.verdict == QT_CLOSED && sWorld.draws == 0);
    v = dry(&a, 5, -1), CHECK(v.verdict == QT_CLOSED); /* a float for a picture command is stepped over */
    v = dry(&a, 6, -1), CHECK(v.verdict == QT_SCENE); /* a float that would be computed with is not ours to guess */
    v = dry(&a, 7, -1), CHECK(v.verdict == QT_SCENE);
    v = dry(&a, 8, -1), CHECK(v.verdict == QT_SCENE);
    v = dry(&a, 9, -1), CHECK(v.verdict == QT_SHOP);
    v = dry(&a, 10, -1), CHECK(v.verdict == QT_MAP && v.args[0] == 1);
    v = dry(&a, 12, -1), CHECK(v.verdict == QT_ASK);
    v = dry(&a, 13, -1), CHECK(v.verdict == QT_SCENE && v.stopCommand == 399);
    v = dry(&a, 14, -1), CHECK(v.verdict == QT_CLOSED);
    v = dry(&a, 99, -1), CHECK(v.verdict == QT_SCENE);
    /* a write a trip could not repeat is nothing but a scene, unless it is the way into the dungeon */
    v = dry(&a, 15, -1), CHECK(v.verdict == QT_DUNGEON);
    v = dry(&a, 16, -1), CHECK(v.verdict == QT_SCENE && v.stopCommand == 277);
    v = dry(&a, 17, -1), CHECK(v.verdict == QT_SCENE && v.stopCommand == 277);
    /* a damaged file must not be read past its end */
    for (i = 0; i < (int)a.size; i += 7) {
        QtWorld w = world();
        QtDry out;
        unsigned char *cut = malloc((size_t)i + 1);

        memcpy(cut, a.file, (size_t)i);
        qt_dry(cut, (size_t)i, 3, &w, &out);
        free(cut);
    }
}

/* ---- the walk: a dorm of four fields made here ---- */

static Asm sDorm;
static unsigned char sHits[5][8 * 0x2c];
static int sNHits[5];

static void hit(int minor, int flagNeeded, int prompt, int name, int script, int major, int toMinor)
{
    unsigned char *r = sHits[minor] + sNHits[minor]++ * 0x2c;

    memset(r, 0, 0x2c);
    le32(r, (uint32_t)flagNeeded), le32(r + 4, ~0u), le32(r + 8, ~0u);
    r[0x0d] = (unsigned char)prompt;
    r[0x0e] = (unsigned char)name;
    r[0x10] = script & 255, r[0x11] = script >> 8;
    r[0x12] = (unsigned char)major, r[0x14] = (unsigned char)toMinor;
}

static void *wRead(void *c, const char *path, size_t *size)
{
    static const char *const names[] = {"f007.bf", "h007_%03d.bin"};
    int major, minor, k;
    unsigned char *d, *p;
    size_t lens[2];

    if (sscanf(path, "field/pack/f%3d_%3d.pac", &major, &minor) != 2 || major != 7 || minor < 1 || minor > 4) return NULL;
    lens[0] = sDorm.size, lens[1] = (size_t)sNHits[minor] * 0x2c;
    d = p = calloc(1, 2 * 256 + sizeof sDorm.file + sizeof sHits[0] + 128);
    for (k = 0; k < 2; k++) {
        char name[32];

        snprintf(name, sizeof name, names[k], minor);
        strcpy((char *)p, name);
        le32(p + 252, (uint32_t)lens[k]);
        memcpy(p + 256, k == 0 ? sDorm.file : sHits[minor], lens[k]);
        p += 256 + ((lens[k] + 63) & ~(size_t)63);
    }
    *size = (size_t)(p - d);
    return d;
}

static void wRelease(void *c, void *d) { free(d); }
static const char *wFieldName(void *c, int major, int minor)
{
    static const char *const n[] = {"", "Room", "Lounge", "Second floor", "Third floor"};

    return major == 7 && minor >= 1 && minor <= 4 ? n[minor] : NULL;
}
static const char *wName(void *c, int i) { return i == 9 ? "Kiosk" : i == 10 ? "Locked room" : NULL; }

static const QtPlace *spot(const QtSpots *s, const char *name)
{
    int i;

    for (i = 0; i < s->count; i++)
        if (strcmp(s->spot[i].name, name) == 0) return &s->spot[i];
    return NULL;
}

static void testWalk(void)
{
    static QtAreas areas;
    static QtSpots spots;
    QtGame g;
    Asm *a = &sDorm;

    memset(&g, 0, sizeof g);
    g.world = world();
    g.read = wRead, g.release = wRelease, g.fieldName = wFieldName, g.name = wName;
    memset(&sWorld, 0, sizeof sWorld);
    sWorld.month = 5, sWorld.day = 10, sWorld.time = 5;
    /* arrival scripts: procedure minor - 1. The third floor's waits with a scene while flag 200 is set. */
    proc(a, "f007_001_init"), put(a, END, 0);
    proc(a, "f007_002_init"), CMD(a, 7, 201), put(a, PUSHREG, 0); /* the lounge's plays a scene while flag 201 is set */
    a->labels[a->nlabels].pc = 0;
    put(a, IF, a->nlabels++), CMD(a, 118, 2), put(a, END, 0);
    a->labels[a->nlabels - 1].pc = a->ncode, put(a, END, 0);
    proc(a, "f007_003_init"), CMD(a, 8, 210), put(a, END, 0); /* the second floor's sets a flag of its own */
    proc(a, "f007_004_init"), CMD(a, 7, 200), put(a, PUSHREG, 0);
    a->labels[a->nlabels].pc = 0;
    put(a, IF, a->nlabels++), CMD(a, 118, 1), put(a, END, 0);
    a->labels[a->nlabels - 1].pc = a->ncode, put(a, END, 0);
    proc(a, "shop"), CMD(a, 42, 1), put(a, END, 0);              /* 4 */
    proc(a, "locked"), CMD(a, 0, 1), put(a, END, 0);             /* 5 */
    proc(a, "event"), CMD(a, 118, 5), put(a, END, 0);            /* 6 */
    proc(a, "up"), CMD(a, 8, 150), CMD(a, 33, 7, 3, 0, 0), put(a, END, 0); /* 7 */
    finish(a);
    hit(2, -1, 1, 1, 7, 0, 0);       /* lounge -> second floor, by a script that sets flag 150 */
    hit(2, -1, 1, 9, 4, 0, 0);       /* a kiosk in the lounge */
    hit(2, -1, 1, 10, 5, 0, 0);      /* a locked door: only a message */
    hit(3, -1, 1, 1, 0xffff, 7, 1);  /* second floor -> your room, no script */
    hit(3, 150, 1, 1, 0xffff, 7, 4); /* -> third floor, a door there only with flag 150 */

    qt_areas(&g, 7, 2, &areas);
    CHECK(areas.count == 1 && areas.area[0].here);
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(spot(&spots, "Second floor") && spot(&spots, "Room") && spot(&spots, "Third floor"));
    CHECK(spot(&spots, "Kiosk") && spot(&spots, "Kiosk")->shop == 1 && spot(&spots, "Kiosk")->hit == 1);
    CHECK(!spot(&spots, "Locked room") && !spot(&spots, "Lounge"));
    /* the way there goes through the second floor: it carries the door's flag and what arriving on that floor writes; the floor itself gets only the door's (its arrival runs) */
    CHECK(spot(&spots, "Room") && spot(&spots, "Room")->nwrites == 2 && spot(&spots, "Room")->writeFlag[0] == 150 && spot(&spots, "Room")->writeFlag[1] == 210 && spot(&spots, "Room")->shop == 0);
    CHECK(spot(&spots, "Second floor")->nwrites == 1 && spot(&spots, "Second floor")->writeFlag[0] == 150);
    CHECK(sWorld.flags[150] == 0);

    /* a scene waits on the third floor: it is not offered */
    sWorld.flags[200] = 1;
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(spot(&spots, "Second floor") && !spot(&spots, "Third floor"));
    sWorld.flags[200] = 0;

    /* a trigger walked over in the second floor: nothing beyond it, none of its doors */
    hit(3, -1, 0, 0, 6, 0, 0);
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(!spot(&spots, "Second floor") && !spot(&spots, "Room") && !spot(&spots, "Third floor") && spot(&spots, "Kiosk"));
    sNHits[3]--;

    /* a walk-over that only the arrival arms (the shrine on its festival evening): found, so the floor is not offered */
    hit(3, 210, 0, 0, 6, 0, 0);
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(!spot(&spots, "Second floor") && !spot(&spots, "Room") && spot(&spots, "Kiosk"));
    sNHits[3]--;
    CHECK(sWorld.flags[210] == 0);

    /* one stands in the lounge and its arrival would play a scene: a trip to a door of it loads it again, so none of its doors is offered; the way out of it runs nothing */
    sWorld.flags[201] = 1;
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(!spot(&spots, "Kiosk") && spot(&spots, "Second floor") && spot(&spots, "Room"));
    sWorld.flags[201] = 0;
    qt_spots(&g, 7, 2, &areas.area[0], &spots);
    CHECK(spot(&spots, "Kiosk"));

    CHECK(qt_known(7, 0) && !qt_known(23, 0) && qt_known(4, 1) && !qt_known(7, 1));
}

int main(void)
{
    testDry();
    testWalk();
    if (failures) return 1;
    puts("qtravel_test: ok");
    return 0;
}
