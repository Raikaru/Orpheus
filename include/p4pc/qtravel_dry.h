/* The dry run of a field script procedure (Quick travel, include/p4pc/qtravel.h): what would this door do now?
 *
 * The procedure's bytecode is interpreted here, never by the game's script machine. No command handler of the game is ever called. The only way to the game is the QtWorld below,
 * which only reads. Writes the procedure makes (flags, script variables) go into a scratch copy that lives for one run. A command that is on neither list (the readers, the
 * pictures-and-sound commands that are stepped over) ends the run as "a scene waits": the door is not offered.
 *
 * Plain C, no game headers: the host test drives it with programs of its own. */
#ifndef P4PC_QTRAVEL_DRY_H
#define P4PC_QTRAVEL_DRY_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The game as a door may ask about it. Every function only reads. */
typedef struct QtWorld {
    void *ctx;
    int (*flag)(void *ctx, int id);
    int (*month)(void *ctx);
    int (*day)(void *ctx);
    int (*weekDay)(void *ctx);
    int (*time)(void *ctx);
    int (*dateInRange)(void *ctx, int startMonth, int startDay, int endMonth, int endDay);
    int (*partyId)(void *ctx, int slot);
    int (*hp)(void *ctx, int member);
    int (*followerInBattle)(void *ctx, int follower);
    int (*global)(void *ctx, int index); /* the scripts' shared integers */
    /* The rarer readers, by their command number: 201 a member's condition (arg), 331 a day event's delivery is due, 370 a friend could phone today, 464 Aragaki's equipment count, 218 a social link's level (arg). */
    int (*other)(void *ctx, int command, int arg);
    int phase; /* -1: the procedure is a door's; 0..3: it is a field's own arrival script at that step (GET_FIELD_SCRIPT_PHASE) */
} QtWorld;

enum QtVerdict {
    QT_CLOSED, /* nothing happens, or the game only says something */
    QT_FIELD,  /* leads to a field: args = major, minor, entry, altMinor */
    QT_MAP,    /* opens the town map: args[0] = the map's mode */
    QT_SHOP,   /* opens a shop or a menu of its own */
    QT_ASK,    /* asks a question first */
    QT_DUNGEON, /* goes into the dungeon: a way out that is never offered, and no scene */
    QT_SCENE   /* something else: an event, a battle, a command we do not know */
};

#define QT_MAX_WRITES 16

typedef struct QtDry {
    int verdict;
    int args[4];
    int said;                  /* it showed a message on the way */
    int stopCommand;           /* the command that made it QT_SCENE (-1: none) */
    int nwrites, writeFlag[QT_MAX_WRITES], writeValue[QT_MAX_WRITES]; /* the flags it set and cleared on the way, in order */
    int places[6], hasPlaces;  /* the town map's setup: which of the six places it offers */
} QtDry;

/* The number of the procedure called `name` in the FLW0 script, -1 when there is none or the file is not a script. */
int qt_proc(const void *script, size_t size, const char *name);

/* Runs procedure `proc` dry. 0, or -1 when the file or the number is bad (out is QT_SCENE then). */
int qt_dry(const void *script, size_t size, int proc, const QtWorld *world, QtDry *out);

#ifdef __cplusplus
}
#endif

#endif
