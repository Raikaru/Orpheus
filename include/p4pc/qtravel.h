/* Quick travel (docs/EXTRAS.md): the places the player can go to right now, asked of the game's own field scripts.
 *
 * Nothing here knows a story rule. From the field the player stands in, every door of the hit table is run dry (p4pc/qtravel_dry.h): a place is offered only when the game's own doors lead
 * there through open ones, without a scene, a question or a refusal on the way, and the town map offers only what its own setup procedure offers. A field whose arrival script has something
 * to say or play, and one in which a scene waits where the player walks, is left out; so is everything beyond it.
 *
 * Plain C, no game headers: the game is the QtGame below (include/p4pc/qtravel_game.inc fills it in). */
#ifndef P4PC_QTRAVEL_H
#define P4PC_QTRAVEL_H

#include "p4pc/qtravel_dry.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct QtGame {
    QtWorld world;
    /* A file of the disc, whole (through the mods' own file layer); NULL when there is none. */
    void *(*read)(void *ctx, const char *path, size_t *size);
    void (*release)(void *ctx, void *data);
    /* The game's names of places: the name of a field, and name number `index` of the hit tables. NULL or "" for none. */
    const char *(*fieldName)(void *ctx, int major, int minor);
    const char *(*name)(void *ctx, int index);
    int scenario; /* 0 The Journey, 1 The Answer */
    /* Each door's verdict, for the log of a test run (NULL: none). */
    void (*trace)(void *ctx, int major, int minor, const char *what, const QtDry *verdict);
} QtGame;

#define QT_WRITES 24
#define QT_SPOTS 40
#define QT_AREAS 6

typedef struct QtPlace {
    char name[40];
    int major, minor, entry, altMinor;
    int hit;    /* -1: arrive at the entry; else stand at this row of the field's hit table (a door) */
    int shop;   /* 1: a shop or facility behind a door (the Start list); 0: a room (the first list) */
    int nwrites; /* the flags the doors and the town map set on the way, to be applied in order */
    int writeFlag[QT_WRITES];
    unsigned char writeValue[QT_WRITES];
} QtPlace;

typedef struct QtArea {
    char name[40];
    int major;    /* the major of its fields */
    int here;     /* the player is in it */
    QtPlace root; /* where one arrives in it (the start field's own area: its main field) */
} QtArea;

typedef struct QtAreas {
    int count;
    QtArea area[QT_AREAS];
} QtAreas;

typedef struct QtSpots {
    int count;
    QtPlace spot[QT_SPOTS];
} QtSpots;

/* For the game side, which is pasted into one of the game's units and keeps off the C library: a line on stderr, a trace that prints every verdict when P4PC_QTRAVEL_LOG=1 (test runs),
 * and a copy of a file's bytes with its free. */
void qt_log(const char *format, ...);
void qt_log_trace(void *ctx, int major, int minor, const char *what, const QtDry *verdict);
void *qt_copy(const void *data, size_t size);
void qt_free(void *data);

/* Every door and every arrival step of one field, run dry: how many procedures ran, -1 when the field has no pack. */
int qt_all_doors(const QtGame *game, int major, int minor);

/* P4PC_QTRAVEL_CHECK=1 (test runs, src/platform/qtravel_check.c): at the next opening of the list, every door of the disc is run dry against the game as it is, and the game's whole
 * memory is compared before and after. Nothing without the variable. */
void qt_check(const QtGame *game, int major, int minor);

/* The game side hands its readers over as arguments. It is pasted into a unit of the game, which the 64-bit build rewrites so that a function or a pointer kept in a struct becomes a
 * 4-byte console address: that side may neither fill a QtGame itself nor read a pointer out of one of the structs here (keep them free of pointers it reads). */
void qt_game_init(QtGame *game, int scenario, int (*flag)(void *, int), int (*month)(void *), int (*day)(void *), int (*weekDay)(void *), int (*time)(void *),
                  int (*dateInRange)(void *, int, int, int, int), int (*partyId)(void *, int), int (*hp)(void *, int), int (*followerInBattle)(void *, int), int (*global)(void *, int),
                  int (*other)(void *, int, int), void *(*read)(void *, const char *, size_t *), void (*release)(void *, void *), const char *(*fieldName)(void *, int, int),
                  const char *(*name)(void *, int));

/* 1 when the field's major is one that Quick travel knows (town, school, dorm; The Answer's dorm and mall). */
int qt_known(int major, int scenario);

/* The areas that have at least one place to offer from field (major, minor). */
void qt_areas(const QtGame *game, int major, int minor, QtAreas *out);

/* The places of one area, as seen from field (major, minor). */
void qt_spots(const QtGame *game, int major, int minor, const QtArea *area, QtSpots *out);

#ifdef __cplusplus
}
#endif

#endif
