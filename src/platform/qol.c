/* The extras (include/p4pc/qol.h, docs/EXTRAS.md): the table, the question every hook asks, and the [extras] section of the settings file.
 *
 * All switches are off unless the settings file or P4PC_EXTRAS says otherwise; a test or gate run has no settings file (P4PC_CONFIG=none), so it plays the original game.
 * Game thread only. */
#include "p4pc/qol.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "config/p4cfg.h"
#include "p4pc/hostpath.h"

/* 0 in The Journey, not 0 in The Answer (the game's own: src/Main/g_data_2.c, 0x0017D7F0). */
extern uint32_t datGetScenarioMode(void);

/* One row per switch. A row is `listed` once its feature is in the build. (The blank lines keep two branches that each switch a row on from touching.) */
static const P4QolInfo kQol[P4QOL_COUNT] = {
    [P4QOL_DIRECT_COMMANDS] = {"direct_commands", "Direct commands",
                               "In a fight, set a friend to Direct Commands in Tactics. You then choose what that friend does.",
                               P4QOL_JOURNEY | P4QOL_ANSWER,
                               1},

    [P4QOL_QUICK_TRAVEL] = {"quick_travel", "Quick travel",
                            "Square lists the places you can go to right now; Start the shops here, Select the map.",
                            P4QOL_JOURNEY | P4QOL_ANSWER,
                            1},

    [P4QOL_CHOOSE_SKILLS] = {"choose_skills", "Choose skills",
                             "At a fusion, you choose the skills the new Persona gets.",
                             P4QOL_JOURNEY | P4QOL_ANSWER,
                             1},

    [P4QOL_EQUIP_ALL] = {"equip_all", "Everyone's gear",
                         "Equip in the camp menu changes everyone's gear, also friends who aren't with you.",
                         P4QOL_JOURNEY | P4QOL_ANSWER,
                         1},

    [P4QOL_NEVER_TIRED] = {"never_tired", "Never tired",
                           "Nobody gets tired in Tartarus.",
                           P4QOL_JOURNEY | P4QOL_ANSWER,
                           1},

    [P4QOL_SHARED_EXP] = {"shared_exp", "Shared EXP",
                          "Friends who aren't fighting get the same EXP too.",
                          P4QOL_JOURNEY | P4QOL_ANSWER,
                          1},

    [P4QOL_HIGHEST_FLOOR] = {"highest_floor", "Highest floor",
                             "At the Tartarus entrance, go up to 2F or to the highest floor you reached.",
                             P4QOL_JOURNEY,
                             1},

    [P4QOL_NIGHT_SHOPS] = {"night_shops", "Night shops",
                           "The police station and Be Blue V are also open at night.",
                           P4QOL_JOURNEY,
                           1},
};

static int sRead;
static unsigned char sOn[P4QOL_COUNT];
static int (*sBlocked)(void);

const P4QolInfo *p4qol_info(int id)
{
    return id >= 0 && id < P4QOL_COUNT ? &kQol[id] : NULL;
}

static const char *environment(void)
{
    const char *v = p4_host_getenv("P4PC_EXTRAS");

    return v != NULL && v[0] != '\0' ? v : NULL;
}

int p4qol_locked(void)
{
    return environment() != NULL;
}

/* Whether the comma list `list` names `key` ("all" names every one). */
static int names(const char *list, const char *key)
{
    const size_t n = strlen(key);

    while (*list != '\0') {
        size_t len;

        while (*list == ' ' || *list == ',') list++;
        len = strcspn(list, ",");
        while (len > 0 && list[len - 1] == ' ') len--;
        if ((len == n && memcmp(list, key, n) == 0) || (len == 3 && memcmp(list, "all", 3) == 0)) return 1;
        list += strcspn(list, ",");
    }
    return 0;
}

static void settingKey(const char *name, char *out, size_t cap)
{
    snprintf(out, cap, "extras.%s", name);
}

static void readSettings(void)
{
    const char *env;

    if (sRead) return;
    sRead = 1;
    env = environment();
    for (int i = 0; i < P4QOL_COUNT; i++) {
        char key[64];

        settingKey(kQol[i].key, key, sizeof key);
        sOn[i] = env != NULL ? names(env, kQol[i].key) : p4cfg_int(key, 0) != 0;
        if (sOn[i]) fprintf(stderr, "p4qol: %s is on\n", kQol[i].key);
    }
}

void p4qol_reload(void)
{
    sRead = 0;
}

int p4qol_setting(int id)
{
    if (id < 0 || id >= P4QOL_COUNT) return 0;
    readSettings();
    return sOn[id];
}

void p4qol_set_blocker(int (*blocked)(void))
{
    sBlocked = blocked;
}

int p4qol_on(int id)
{
    if (!p4qol_setting(id)) return 0;
    if (sBlocked != NULL && sBlocked()) return 0;
    return (kQol[id].story & (datGetScenarioMode() != 0 ? (unsigned)P4QOL_ANSWER : (unsigned)P4QOL_JOURNEY)) != 0;
}

int p4qol_set(int id, int on)
{
    char key[64];

    if (id < 0 || id >= P4QOL_COUNT || p4qol_locked()) return -1;
    readSettings();
    settingKey(kQol[id].key, key, sizeof key);
    if (p4cfg_set_str(key, on ? "1" : "0") != 0) return -1;
    sOn[id] = on != 0;
    fprintf(stderr, "p4qol: %s turned %s\n", kQol[id].key, on ? "on" : "off");
    return 0;
}

int p4qol_value(const char *name, int fallback)
{
    char key[64];

    settingKey(name, key, sizeof key);
    return p4cfg_int(key, fallback);
}

int p4qol_set_value(const char *name, int value)
{
    char key[64], text[16];

    settingKey(name, key, sizeof key);
    snprintf(text, sizeof text, "%d", value);
    return p4cfg_set_str(key, text);
}
