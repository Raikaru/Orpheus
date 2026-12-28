/* The extras: Orpheus' own quality-of-life switches (docs/EXTRAS.md). Each one is off until the player turns it on, on the EXTRAS page of CONFIG (the title's and the camp's) or with
 * its key in the [extras] section of orpheus.ini. With a switch off the game is the original game: the code behind it does nothing and draws nothing.
 *
 * A hook in the game asks one question, p4qol_on(), and does nothing when the answer is 0. The settings live in Orpheus' settings file only, never in a save.
 * All calls are game-thread only. */
#ifndef P4PC_QOL_H
#define P4PC_QOL_H

#ifdef __cplusplus
extern "C" {
#endif

/* The switches. The order is the order of the EXTRAS page. */
enum P4QolId {
    P4QOL_DIRECT_COMMANDS, /* Tactics: "Direct Commands", you choose what that friend does */
    P4QOL_QUICK_TRAVEL,    /* a button lists the places you can go to right now */
    P4QOL_CHOOSE_SKILLS,   /* at a fusion you pick the skills the new Persona inherits */
    P4QOL_EQUIP_ALL,       /* the camp's Equip lists every friend of the party */
    P4QOL_NEVER_TIRED,     /* nobody gets tired in Tartarus */
    P4QOL_SHARED_EXP,      /* every member of the party gets the experience */
    P4QOL_HIGHEST_FLOOR,   /* from the Tartarus entrance back to the highest floor reached */
    P4QOL_NIGHT_SHOPS,     /* the police station and Be Blue V are open at night */
    P4QOL_COUNT
};

/* The parts of the story a switch does something in. */
enum { P4QOL_JOURNEY = 1, P4QOL_ANSWER = 2 };

/* One row of the table (src/platform/qol.c). The texts are plain ASCII (the game's font draws them). */
typedef struct P4QolInfo {
    const char *key;  /* in the [extras] section */
    const char *name; /* the row of the EXTRAS page, at most 17 characters */
    const char *help; /* one sentence, at most 105 characters (three lines of the help plate) */
    unsigned story;   /* P4QOL_JOURNEY | P4QOL_ANSWER */
    int listed;       /* 1: the feature is in this build and has a row on the page */
} P4QolInfo;

/* 1 when the extra is in effect right now: the player turned it on, the story being played is one of its parts and nothing holds the extras back.
 * This is the question every hook in the game asks. */
int p4qol_on(int id);

/* The player's own choice (what the page shows), whatever is being played. */
int p4qol_setting(int id);
/* Stores the choice ([extras] <key> = 0 / 1). 0, or -1 when the settings file cannot be written (nothing changes then). */
int p4qol_set(int id, int on);

/* 1 while P4PC_EXTRAS (a comma list of keys, "all" or "none") decides instead of the settings file. */
int p4qol_locked(void);

/* The table's row, NULL for a number outside it. */
const P4QolInfo *p4qol_info(int id);

/* A way of playing with rules of its own holds every extra back: while the test answers 1, p4qol_on() is 0 (the player's choices stay as they are).
 * One test for the whole program; NULL takes it away. */
void p4qol_set_blocker(int (*blocked)(void));

/* A small number an extra remembers between runs (never in a save): the key `name` of the [extras] section. */
int p4qol_value(const char *name, int fallback);
int p4qol_set_value(const char *name, int value);

/* Forget what was read from the settings (the host tests change the table under us). */
void p4qol_reload(void);

#ifdef __cplusplus
}
#endif

#endif
