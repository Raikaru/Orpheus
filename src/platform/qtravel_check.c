/* The proof that asking changes nothing (include/p4pc/qtravel.h, qt_check): test runs only, P4PC_QTRAVEL_CHECK=1.
 *
 * Every field pack of the town, school and dorm is read first. Then the game's memory (the PS2's RAM in the port: flags, items, counters, money, the random generators, sound
 * requests, tasks, everything the game keeps) is copied, every door and arrival step of every field is run dry against the live game, the lists are built as the button builds
 * them, and the memory is compared with the copy. */
#include "p4pc/qtravel.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "p4pc/guest.h"

#define RAM_FIRST 0x00100000u
#define RAM_SIZE (0x02000000u - RAM_FIRST) /* as the RAM dump takes it (state_dump.c) */
#define FILES 300

static struct {
    char path[64];
    void *data;
    size_t size;
} sFiles[FILES];
static int sNFiles;

static void *cached(void *ctx, const char *path, size_t *size)
{
    int i;

    (void)ctx;
    for (i = 0; i < sNFiles; i++)
        if (strcmp(sFiles[i].path, path) == 0) {
            *size = sFiles[i].size;
            return qt_copy(sFiles[i].data, sFiles[i].size);
        }
    return NULL;
}

static void uncached(void *ctx, void *data)
{
    (void)ctx;
    qt_free(data);
}

static void load(const QtGame *game, const char *path)
{
    size_t size = 0;
    void *data = sNFiles < FILES ? game->read(game->world.ctx, path, &size) : NULL;

    if (data == NULL) return;
    snprintf(sFiles[sNFiles].path, sizeof sFiles[0].path, "%s", path);
    sFiles[sNFiles].data = data;
    sFiles[sNFiles++].size = size;
}

static int sStops[1024]; /* how many runs each command ended: a reader among them would be one to add */

/* Where a scene waits today, for choosing what a test run should look at: a door that would start an event, or a field that would do something as one arrives. */
static void scenes(void *ctx, int major, int minor, const char *what, const QtDry *v)
{
    (void)ctx;
    if (v->verdict == QT_SCENE && v->stopCommand >= 0 && v->stopCommand < 1024) sStops[v->stopCommand]++;
    if ((v->verdict == QT_SCENE && v->stopCommand == 118) || (strncmp(what, "arrive", 6) == 0 && v->verdict != QT_CLOSED))
        qt_log("check: a scene waits: f%03d_%03d %s (verdict %d, command %d)", major, minor, what, v->verdict, v->stopCommand);
}

void qt_check(const QtGame *game, int major, int minor)
{
    static const int kMajors[] = {4, 5, 6, 7, 8, 9, 10, 12};
    const char *e = getenv("P4PC_QTRAVEL_CHECK");
    static QtAreas areas;
    static QtSpots spots;
    unsigned char *copy;
    const unsigned char *ram;
    QtGame g;
    char path[64];
    int m, n, fields = 0, runs = 0, changed = 0, i;
    size_t k;

    if (e == NULL || e[0] != '1') return;
    for (m = 0; m < (int)(sizeof kMajors / sizeof kMajors[0]); m++)
        for (n = 1; n < 30; n++) {
            snprintf(path, sizeof path, "field/pack/f%03d_%03d.pac", kMajors[m], n);
            load(game, path);
        }
    load(game, "field/script/lmap.bf");
    g = *game;
    g.read = cached;
    g.release = uncached;
    g.trace = scenes;
    memset(sStops, 0, sizeof sStops);
    copy = malloc(RAM_SIZE);
    if (copy == NULL) return;
    ram = P4_G2H(RAM_FIRST);
    memcpy(copy, ram, RAM_SIZE);
    for (m = 0; m < (int)(sizeof kMajors / sizeof kMajors[0]); m++)
        for (n = 1; n < 30; n++) {
            const int r = qt_all_doors(&g, kMajors[m], n);

            if (r >= 0) runs += r, fields++;
        }
    for (i = 0; i < 1024; i++)
        if (sStops[i] != 0) qt_log("check: command %d ended %d run(s)", i, sStops[i]);
    g.trace = NULL;
    qt_areas(&g, major, minor, &areas);
    for (i = 0; i < areas.count; i++) {
        int n_;

        qt_spots(&g, major, minor, &areas.area[i], &spots);
        for (n_ = 0; n_ < spots.count; n_++)
            qt_log("check: offers %s%s: %s (f%03d_%03d entry %d hit %d%s)", areas.area[i].name, areas.area[i].here ? " [here]" : "", spots.spot[n_].name, spots.spot[n_].major, spots.spot[n_].minor,
                   spots.spot[n_].entry, spots.spot[n_].hit, spots.spot[n_].shop ? ", shop" : "");
    }
    for (k = 0; k < RAM_SIZE; k++)
        if (ram[k] != copy[k]) {
            if (changed++ < 16) qt_log("check: byte at %08x was %02x, is %02x", (unsigned)(RAM_FIRST + k), copy[k], ram[k]);
        }
    qt_log("check: %d procedures run dry in %d fields, and the lists from f%03d_%03d: %d of the game's %u bytes of memory changed", runs, fields, major, minor, changed, (unsigned)RAM_SIZE);
    free(copy);
    for (i = 0; i < sNFiles; i++) qt_free(sFiles[i].data);
    sNFiles = 0;
}
