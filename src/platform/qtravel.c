/* Quick travel (include/p4pc/qtravel.h): the walk over the field's doors.
 *
 * A field pack (field/pack/fMMM_NNN.pac) is a list of entries, each a 256-byte head (name, size) and the data padded to 64 bytes; fMMM.bf is the field's script and hMMM_NNN.bin its hit
 * table, 44 bytes a row (FldHitRecord). A field's arrival script is procedure NNN - 1. The town map is field/script/lmap.bf: init_lmap says which places it offers, procedure p + 1 goes to
 * place p. */
#include "p4pc/qtravel.h"

#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define HIT_ROW 0x2c
#define QT_NODES 48

/* The areas, and the town map's number of each (-1: the town map does not go there). The Answer's two have no town map. */
static const struct AreaDef {
    const char *name;
    int major, place, mainMinor, scenario;
} kAreas[] = {
    {"Iwatodai Dorm", 7, 5, 2, 0},
    {"Gekkoukan High", 6, 0, 2, 0},
    {"Paulownia Mall", 8, 1, 1, 0},
    {"Port Island Station", 10, 2, 1, 0},
    {"Iwatodai Strip Mall", 9, 3, 1, 0},
    {"Naganaki Shrine", 12, 4, 1, 0},
    {"Iwatodai Dorm", 4, -1, 10, 1},
    {"Paulownia Mall", 5, -1, 1, 1},
};
#define AREAS ((int)(sizeof kAreas / sizeof kAreas[0]))

/* Doors that are no place to go: nothing, the toilets, the vending machines, the way out ("Town Map"). */
static int noPlace(int name)
{
    return name == 0 || name == 25 || name == 26 || name == 51 || name == 106;
}

typedef struct Hit {
    int need[3];
    int prompt, name, script, major, minor, entry;
} Hit;

typedef struct Pack {
    void *file;
    const unsigned char *script, *hits;
    size_t scriptSize, nhits;
} Pack;

static uint32_t u32(const unsigned char *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int u16(const unsigned char *p)
{
    return p[0] | p[1] << 8;
}

static int same(const char *a, const char *b)
{
    for (; *a && *b; a++, b++) {
        const char x = *a >= 'A' && *a <= 'Z' ? (char)(*a + 32) : *a;
        const char y = *b >= 'A' && *b <= 'Z' ? (char)(*b + 32) : *b;

        if (x != y) return 0;
    }
    return *a == *b;
}

static void packClose(const QtGame *g, Pack *p)
{
    if (p->file != NULL) g->release(g->world.ctx, p->file);
    memset(p, 0, sizeof *p);
}

static int packOpen(const QtGame *g, int major, int minor, Pack *p)
{
    char path[64], bf[32], hits[32];
    const unsigned char *d;
    size_t size = 0, off = 0;

    memset(p, 0, sizeof *p);
    snprintf(path, sizeof path, "field/pack/f%03d_%03d.pac", major, minor);
    p->file = g->read(g->world.ctx, path, &size);
    if (p->file == NULL) return 0;
    snprintf(bf, sizeof bf, "f%03d.bf", major);
    snprintf(hits, sizeof hits, "h%03d_%03d.bin", major, minor);
    d = p->file;
    while (off + 256 <= size) {
        char name[253];
        const uint32_t n = u32(d + off + 252);

        memcpy(name, d + off, 252);
        name[252] = '\0';
        if (name[0] == '\0' || n > size - off - 256) break;
        if (same(name, bf)) p->script = d + off + 256, p->scriptSize = n;
        if (same(name, hits)) p->hits = d + off + 256, p->nhits = n / HIT_ROW;
        off += 256 + (((size_t)n + 63) & ~(size_t)63);
    }
    if (p->script == NULL || p->hits == NULL) {
        packClose(g, p);
        return 0;
    }
    return 1;
}

static void hitRow(const Pack *p, size_t i, Hit *h)
{
    const unsigned char *r = p->hits + i * HIT_ROW;
    int k;

    for (k = 0; k < 3; k++) h->need[k] = (int32_t)u32(r + 4 * k);
    h->prompt = r[0x0d];
    h->name = u16(r + 0x0e);
    h->script = u16(r + 0x10);
    h->major = u16(r + 0x12);
    h->minor = u16(r + 0x14);
    h->entry = u16(r + 0x16);
}

/* The world as it will be at this point of the way: the flags the doors passed so far have set. */
typedef struct Way {
    const QtGame *game;
    const QtPlace *at;
    QtWorld world;
} Way;

static int wayFlag(void *ctx, int id)
{
    const Way *w = ctx;
    int i;

    for (i = w->at->nwrites - 1; i >= 0; i--)
        if (w->at->writeFlag[i] == id) return w->at->writeValue[i];
    return w->game->world.flag(w->game->world.ctx, id);
}

#define FORWARD(name, params, args) \
    static int way_##name params { const Way *w = ctx; return w->game->world.name args; }
FORWARD(month, (void *ctx), (w->game->world.ctx))
FORWARD(day, (void *ctx), (w->game->world.ctx))
FORWARD(weekDay, (void *ctx), (w->game->world.ctx))
FORWARD(time, (void *ctx), (w->game->world.ctx))
FORWARD(dateInRange, (void *ctx, int a, int b, int c, int d), (w->game->world.ctx, a, b, c, d))
FORWARD(partyId, (void *ctx, int s), (w->game->world.ctx, s))
FORWARD(hp, (void *ctx, int m), (w->game->world.ctx, m))
FORWARD(followerInBattle, (void *ctx, int f), (w->game->world.ctx, f))
FORWARD(global, (void *ctx, int i), (w->game->world.ctx, i))
FORWARD(other, (void *ctx, int c, int a), (w->game->world.ctx, c, a))

/* One procedure, dry, from the state at `at`. */
static void run(const QtGame *g, const QtPlace *at, const void *script, size_t size, int proc, int phase, QtDry *out)
{
    Way way = {g, at, {0}};

    way.world.ctx = &way;
    way.world.flag = wayFlag;
    way.world.month = way_month;
    way.world.day = way_day;
    way.world.weekDay = way_weekDay;
    way.world.time = way_time;
    way.world.dateInRange = way_dateInRange;
    way.world.partyId = way_partyId;
    way.world.hp = way_hp;
    way.world.followerInBattle = way_followerInBattle;
    way.world.global = way_global;
    way.world.other = way_other;
    way.world.phase = phase;
    qt_dry(script, size, proc, &way.world, out);
}

/* The flags `v` wrote, after those already on the way; 0 when there are too many to repeat. */
static int addWrites(QtPlace *p, const QtDry *v)
{
    int i, k;

    for (i = 0; i < v->nwrites; i++) {
        for (k = 0; k < p->nwrites && p->writeFlag[k] != v->writeFlag[i]; k++) {}
        if (k == p->nwrites) {
            if (p->nwrites >= QT_WRITES) return 0;
            p->writeFlag[p->nwrites++] = v->writeFlag[i];
        }
        p->writeValue[k] = (unsigned char)(v->writeValue[i] != 0);
    }
    return 1;
}

static int active(const QtGame *g, const QtPlace *at, const Hit *h)
{
    Way way = {g, at, {0}};
    int k;

    for (k = 0; k < 3; k++)
        if (h->need[k] != -1 && !wayFlag(&way, h->need[k])) return 0;
    return 1;
}

static void trace(const QtGame *g, int major, int minor, const char *what, const QtDry *v)
{
    if (g->trace != NULL) g->trace(g->world.ctx, major, minor, what, v);
}

/* 1 when arriving in the field plays or says nothing: its arrival script, run dry at each of its four steps, does nothing that could be seen as a scene.
 * `seen` is `at` with the flags that arrival writes: what the field's triggers and doors find (a scene's flag is often set only as one arrives). */
static int quietArrival(const QtGame *g, const QtPlace *at, const Pack *p, QtPlace *seen)
{
    int phase;

    for (phase = 0; phase < 4; phase++) {
        QtDry v;
        char what[24];

        run(g, seen, p->script, p->scriptSize, at->minor - 1, phase, &v);
        snprintf(what, sizeof what, "arrive%d", phase);
        trace(g, at->major, at->minor, what, &v);
        if (v.verdict != QT_CLOSED || v.said || !addWrites(seen, &v)) return 0;
    }
    return 1;
}

/* 1 when a trigger the player only has to walk over in this field would start something: nothing may pass through, and no door of it may be jumped to. */
static int sceneUnderfoot(const QtGame *g, const QtPlace *at, const Pack *p)
{
    size_t i;

    for (i = 0; i < p->nhits; i++) {
        Hit h;
        QtDry v;

        hitRow(p, i, &h);
        if (h.prompt != 0 || h.script == 0xffff || !active(g, at, &h)) continue;
        run(g, at, p->script, p->scriptSize, h.script, -1, &v);
        if (v.verdict != QT_CLOSED && v.verdict != QT_FIELD && v.verdict != QT_MAP && v.verdict != QT_DUNGEON) {
            trace(g, at->major, at->minor, "underfoot", &v);
            return 1;
        }
    }
    return 0;
}

typedef struct Walk {
    const QtGame *game;
    int major; /* the area's */
    int n, start;
    QtPlace node[QT_NODES];
    QtPlace door[QT_SPOTS];
    int doorName[QT_SPOTS], ndoors;
    int map;      /* a door leads to the town map */
    QtPlace toMap; /* the state at it */
} Walk;

static void queue(Walk *w, const QtPlace *from, const QtDry *v, int major, int minor, int entry, int altMinor)
{
    QtPlace next;
    int i;

    if (major != w->major || w->n >= QT_NODES) return;
    for (i = 0; i < w->n; i++)
        if (w->node[i].major == major && w->node[i].minor == minor) return;
    next = *from;
    next.major = major;
    next.minor = minor;
    next.entry = entry;
    next.altMinor = altMinor;
    next.hit = -1;
    if (v != NULL && !addWrites(&next, v)) return;
    w->node[w->n++] = next;
}

/* Every place of the start node's area that open doors lead to. `arrived`: the start node is one the player arrives in (not the one he stands in). */
static void walk(Walk *w, const QtGame *g, const QtPlace *start, int arrived)
{
    int i, gone[QT_NODES];

    w->game = g;
    w->major = start->major;
    w->n = 1;
    w->node[0] = *start;
    w->ndoors = 0;
    w->map = 0;
    memset(gone, 0, sizeof gone);
    for (i = 0; i < w->n; i++) {
        QtPlace at = w->node[i];
        Pack p;
        size_t k;
        int doors = 1; /* this field's doors may be offered */

        if (!packOpen(g, at.major, at.minor, &p)) {
            gone[i] = 1;
            continue;
        }
        if (i == 0 && !arrived) {
            /* the field one stands in: walking out of it runs nothing, but a trip to one of its own doors loads it afresh, so its arrival runs again and has to be as quiet as anywhere */
            QtPlace seen = at;

            doors = quietArrival(g, &at, &p, &seen) && !sceneUnderfoot(g, &seen, &p);
        }
        if (i > 0 || arrived) {
            QtPlace seen = at;

            if (!quietArrival(g, &at, &p, &seen)) {
                gone[i] = 1;
                packClose(g, &p);
                continue;
            }
            /* from here on the field is as one finds it after arriving; a way through it carries what arriving wrote (walking would have run it) */
            at = seen;
        }
        if (sceneUnderfoot(g, &at, &p)) {
            /* a scene waits where one walks: not a place to arrive in, and nothing is offered through it (the field the player stands in offers nothing either) */
            gone[i] = i > 0 || arrived;
            packClose(g, &p);
            continue;
        }
        for (k = 0; k < p.nhits; k++) {
            Hit h;
            QtDry v;
            int named;

            hitRow(&p, k, &h);
            if (!active(g, &at, &h)) continue;
            if (h.script == 0xffff) {
                if (h.major != 0) queue(w, &at, NULL, h.major, h.minor, h.entry, 0);
                continue;
            }
            run(g, &at, p.script, p.scriptSize, h.script, -1, &v);
            {
                char what[24];

                snprintf(what, sizeof what, "hit%d", (int)k);
                trace(g, at.major, at.minor, what, &v);
            }
            if (v.verdict == QT_FIELD) queue(w, &at, &v, v.args[0], v.args[1], v.args[2], v.args[3]);
            if (v.verdict == QT_MAP && !w->map) {
                w->toMap = at;
                w->map = addWrites(&w->toMap, &v);
            }
            named = doors && h.prompt != 0 && !noPlace(h.name);
            if (named && (v.verdict == QT_FIELD || v.verdict == QT_SHOP || v.verdict == QT_ASK) && w->ndoors < QT_SPOTS) {
                QtPlace *d = &w->door[w->ndoors];

                *d = w->node[i]; /* the trip ends before the door: arriving there is the game's own to run */
                d->hit = (int)k;
                d->shop = v.verdict != QT_FIELD;
                w->doorName[w->ndoors++] = h.name;
            }
        }
        packClose(g, &p);
    }
    for (i = 0; i < w->n; i++)
        if (gone[i]) w->node[i].major = 0;
}

static void named(QtPlace *p, const char *name)
{
    snprintf(p->name, sizeof p->name, "%s", name != NULL ? name : "");
}

static int find(const QtSpots *s, const char *name)
{
    int i;

    for (i = 0; i < s->count; i++)
        if (strcmp(s->spot[i].name, name) == 0) return i;
    return -1;
}

/* The fields and doors of a walk as a list: fields in the order of their numbers, then the doors by field and row, so that the order is the same wherever one stands. The field
 * (skipMajor, skipMinor) the player stands in is not one of them. */
static void listWalk(const Walk *w, int skipMajor, int skipMinor, QtSpots *out)
{
    const QtGame *g = w->game;
    const char *here = g->fieldName(g->world.ctx, skipMajor, skipMinor);
    int minor, i;

    for (minor = 0; minor < 100; minor++) {
        for (i = 0; i < w->n; i++) {
            const QtPlace *n = &w->node[i];
            const char *name;

            if (n->major == 0 || n->minor != minor || (n->major == skipMajor && n->minor == skipMinor)) continue;
            name = g->fieldName(g->world.ctx, n->major, n->minor);
            /* several of the game's fields share a name (a room's other times of day): the first stands for them */
            if (name == NULL || name[0] == '\0' || (here != NULL && strcmp(name, here) == 0) || find(out, name) >= 0 || out->count >= QT_SPOTS) continue;
            out->spot[out->count] = *n;
            named(&out->spot[out->count++], name);
        }
    }
    for (minor = 0; minor < 100; minor++)
    for (i = 0; i < w->ndoors; i++) { /* a field's doors were found in the order of its rows */
        const char *name = g->name(g->world.ctx, w->doorName[i]);
        int at;

        if (w->door[i].major == 0 || w->door[i].minor != minor || name == NULL || name[0] == '\0' || (here != NULL && strcmp(name, here) == 0)) continue;
        at = find(out, name);
        if (at >= 0) {
            /* a door with the field's name: the door's side of it, still a room; a room's or a shop's second door adds nothing */
            if (out->spot[at].hit >= 0) continue;
            out->spot[at] = w->door[i];
            out->spot[at].shop = 0;
            named(&out->spot[at], name);
        } else if (out->count < QT_SPOTS) {
            out->spot[out->count] = w->door[i];
            named(&out->spot[out->count++], name);
        }
    }
}

void qt_log(const char *format, ...)
{
    va_list args;

    va_start(args, format);
    fputs("qtravel: ", stderr);
    vfprintf(stderr, format, args);
    fputc('\n', stderr);
    va_end(args);
}

void qt_log_trace(void *ctx, int major, int minor, const char *what, const QtDry *v)
{
    static int on = -1;

    (void)ctx;
    if (on < 0) {
        const char *e = getenv("P4PC_QTRAVEL_LOG");

        on = e != NULL && e[0] == '1';
    }
    if (on)
        qt_log("f%03d_%03d %s -> %d said=%d stop=%d to=%d/%d/%d writes=%d", major, minor, what, v->verdict, v->said, v->stopCommand, v->args[0], v->args[1], v->args[2], v->nwrites);
}

void *qt_copy(const void *data, size_t size)
{
    void *copy = malloc(size ? size : 1);

    if (copy != NULL) memcpy(copy, data, size);
    return copy;
}

void qt_free(void *data)
{
    free(data);
}

static void startPlace(QtPlace *p, int major, int minor)
{
    memset(p, 0, sizeof *p);
    p->major = major;
    p->minor = minor;
    p->hit = -1;
}

int qt_all_doors(const QtGame *g, int major, int minor)
{
    QtPlace at;
    Pack p;
    QtDry v;
    size_t k;
    int runs = 0, phase;

    if (!packOpen(g, major, minor, &p)) return -1;
    startPlace(&at, major, minor);
    for (phase = 0; phase < 4; phase++, runs++) {
        char what[24];

        run(g, &at, p.script, p.scriptSize, minor - 1, phase, &v);
        snprintf(what, sizeof what, "arrive%d", phase);
        trace(g, major, minor, what, &v);
    }
    for (k = 0; k < p.nhits; k++) {
        Hit h;
        char what[24];

        hitRow(&p, k, &h);
        if (h.script == 0xffff) continue;
        run(g, &at, p.script, p.scriptSize, h.script, -1, &v);
        snprintf(what, sizeof what, "hit%d name %d", (int)k, h.name);
        if (active(g, &at, &h)) trace(g, major, minor, what, &v);
        runs++;
    }
    packClose(g, &p);
    return runs;
}

void qt_game_init(QtGame *game, int scenario, int (*flag)(void *, int), int (*month)(void *), int (*day)(void *), int (*weekDay)(void *), int (*time)(void *),
                  int (*dateInRange)(void *, int, int, int, int), int (*partyId)(void *, int), int (*hp)(void *, int), int (*followerInBattle)(void *, int), int (*global)(void *, int),
                  int (*other)(void *, int, int), void *(*read)(void *, const char *, size_t *), void (*release)(void *, void *), const char *(*fieldName)(void *, int, int),
                  const char *(*name)(void *, int))
{
    memset(game, 0, sizeof *game);
    game->world.flag = flag;
    game->world.month = month;
    game->world.day = day;
    game->world.weekDay = weekDay;
    game->world.time = time;
    game->world.dateInRange = dateInRange;
    game->world.partyId = partyId;
    game->world.hp = hp;
    game->world.followerInBattle = followerInBattle;
    game->world.global = global;
    game->world.other = other;
    game->world.phase = -1;
    game->read = read;
    game->release = release;
    game->fieldName = fieldName;
    game->name = name;
    game->scenario = scenario != 0;
    game->trace = qt_log_trace;
}

int qt_known(int major, int scenario)
{
    int i;

    for (i = 0; i < AREAS; i++)
        if (kAreas[i].major == major && kAreas[i].scenario == (scenario != 0)) return 1;
    return 0;
}

/* Where the town map sends the player for place `place`, and 0 when it offers it not or arriving there would not be quiet. */
static int mapGoes(const QtGame *g, const QtPlace *at, const void *map, size_t size, int place, QtPlace *out)
{
    QtDry v;
    Pack p;
    char name[32];
    static const char *const kProcs[6] = {"lmap_highscool", "lmap_pornian", "lmap_stationfront", "lmap_minato_town", "lmap_temple", "lmap_dormitory"};
    int proc = qt_proc(map, size, kProcs[place]), quiet;

    if (proc < 0) return 0;
    run(g, at, map, size, proc, -1, &v);
    snprintf(name, sizeof name, "map%d", place);
    trace(g, 0, 0, name, &v);
    if (v.verdict != QT_FIELD) return 0;
    *out = *at;
    out->major = v.args[0];
    out->minor = v.args[1];
    out->entry = v.args[2];
    out->altMinor = v.args[3];
    out->hit = -1;
    if (!addWrites(out, &v) || !packOpen(g, out->major, out->minor, &p)) return 0;
    {
        QtPlace seen = *out;

        quiet = quietArrival(g, out, &p, &seen) && !sceneUnderfoot(g, &seen, &p);
    }
    packClose(g, &p);
    return quiet;
}

void qt_areas(const QtGame *g, int major, int minor, QtAreas *out)
{
    Walk *w;
    QtSpots *spots;
    QtPlace here;
    int i, offered[6] = {0}, hereArea = -1;
    void *map = NULL;
    size_t mapSize = 0;
    QtDry setup;

    memset(out, 0, sizeof *out);
    for (i = 0; i < AREAS; i++)
        if (kAreas[i].major == major && kAreas[i].scenario == (g->scenario != 0)) hereArea = i;
    if (hereArea < 0) return;
    w = malloc(sizeof *w);
    spots = calloc(1, sizeof *spots);
    if (w == NULL || spots == NULL) goto done;
    startPlace(&here, major, minor);
    walk(w, g, &here, 0);
    listWalk(w, major, minor, spots);
    if (w->map) {
        map = g->read(g->world.ctx, "field/script/lmap.bf", &mapSize);
        if (map != NULL) {
            const int proc = qt_proc(map, mapSize, "init_lmap");

            if (proc >= 0) {
                run(g, &w->toMap, map, mapSize, proc, -1, &setup);
                trace(g, 0, 0, "init_lmap", &setup);
                if (setup.verdict == QT_CLOSED && setup.hasPlaces) memcpy(offered, setup.places, sizeof offered);
            }
        }
    }
    for (i = 0; i < AREAS && out->count < QT_AREAS; i++) {
        QtArea *a = &out->area[out->count];

        if (kAreas[i].scenario != (g->scenario != 0)) continue;
        snprintf(a->name, sizeof a->name, "%s", kAreas[i].name);
        a->major = kAreas[i].major;
        a->here = i == hereArea;
        if (a->here) {
            if (spots->count == 0) continue;
            startPlace(&a->root, kAreas[i].major, kAreas[i].mainMinor);
            out->count++;
        } else if (map != NULL && kAreas[i].place >= 0 && offered[kAreas[i].place]) {
            if (mapGoes(g, &w->toMap, map, mapSize, kAreas[i].place, &a->root)) {
                named(&a->root, g->fieldName(g->world.ctx, a->root.major, a->root.minor));
                out->count++;
            }
        }
    }
done:
    if (map != NULL) g->release(g->world.ctx, map);
    free(spots);
    free(w);
}

void qt_spots(const QtGame *g, int major, int minor, const QtArea *area, QtSpots *out)
{
    Walk *w = malloc(sizeof *w);

    memset(out, 0, sizeof *out);
    if (w == NULL) return;
    if (area->here) {
        QtPlace here;

        startPlace(&here, major, minor);
        walk(w, g, &here, 0);
        listWalk(w, major, minor, out);
    } else {
        /* first the place the town map itself sends you to, under the area's name; then what is open from there */
        out->spot[0] = area->root;
        out->count = 1;
        walk(w, g, &area->root, 1);
        listWalk(w, area->root.major, area->root.minor, out);
    }
    free(w);
}
