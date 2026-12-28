/* The extra "Direct commands" (include/p4pc/qol_direct.h): who is on it, who is at the wheel, and what that wheel may take. Everything the wheel does with the answer is the
 * game's own code (bcm_main.c, btlAction.c). Game thread only. */
#include "p4pc/qol_direct.h"

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "p4pc/qol.h"

/* The game's own (decomp names). */
extern uint32_t datGetScenarioMode(void);
extern uint32_t datGetFlag(int32_t bit);
extern int32_t datGetAuxData(int32_t idx);
extern void datSetAuxData(int32_t idx, int32_t value);

enum {
    HERO = 1,
    PC_LAST = 10,              /* Koromaru (pcId.h) */
    ACT_FREELY = 1,            /* GameIds/aiTactic.h */
    TACTICS_MEMORY = 391,      /* FLG_OPT_TACTICS_MEMORY (g_flags.h) */
    AUX_FIRST = 0x30, AUX_COUNT = 5 /* DATAUX_BATTLE_COMMAND_MEMORY_COMMAND .. _SUPPORT */
};

static unsigned sMarks;     /* bit pcId: that friend is on Direct Commands */
static int sWheelPc = HERO;
static int sFocusPc = HERO;
static int sItemPc, sItem;  /* who was told to use what in this turn */
static int sWindowShown;
static uint16_t sMemory[PC_LAST + 1][AUX_COUNT];

static int isFriend(int pcId)
{
    return pcId > HERO && pcId <= PC_LAST;
}

static int inEffect(void)
{
    return p4qol_on(P4QOL_DIRECT_COMMANDS);
}

/* The two stories have different parties (The Answer's 9 is Metis). What a story remembers is read from the settings once and then kept here: a settings file that cannot be
 * written costs the choice only at the next start of the game, not at the next fight. */
static unsigned sKept[2];
static int sRead[2];

static unsigned *kept(void)
{
    const int answer = datGetScenarioMode() != 0;

    if (!sRead[answer]) {
        sKept[answer] = (unsigned)p4qol_value(answer ? "direct_friends_answer" : "direct_friends", 0);
        sRead[answer] = 1;
    }
    return &sKept[answer];
}

static void keep(unsigned marks)
{
    unsigned *now = kept();

    if (*now == marks) return;
    *now = marks;
    p4qol_set_value(datGetScenarioMode() != 0 ? "direct_friends_answer" : "direct_friends", (int)marks);
}

void p4direct_fight_start(void)
{
    if (!p4qol_on(P4QOL_DIRECT_COMMANDS)) return;
    sMarks = datGetFlag(TACTICS_MEMORY) ? *kept() : 0;
    if (sMarks != 0) fprintf(stderr, "p4direct: friends on Direct Commands: %#x\n", sMarks);
}

/* Without Tactics Memory the game puts everybody back on Act Freely here: an older choice must not come back when it is turned on again. */
void p4direct_fight_end(void)
{
    if (!p4qol_on(P4QOL_DIRECT_COMMANDS)) return;
    if (!datGetFlag(TACTICS_MEMORY)) sMarks = 0;
    keep(sMarks);
}

static int marked(int pcId, int tactic)
{
    return isFriend(pcId) && tactic == ACT_FREELY && (sMarks >> pcId & 1u) != 0 && inEffect();
}

int p4direct_turn(int pcId, int tactic)
{
    return marked(pcId, tactic);
}

int p4direct_offered(void)
{
    return inEffect();
}

int p4direct_shown(int pcId, int tactic)
{
    return marked(pcId, tactic) ? P4DIRECT_TACTIC : tactic;
}

int p4direct_chosen(int pcId, int tactic)
{
    if (tactic == P4DIRECT_TACTIC) {
        if (isFriend(pcId)) sMarks |= 1u << pcId;
        return ACT_FREELY;
    }
    if (isFriend(pcId) && inEffect()) sMarks &= ~(1u << pcId);
    return tactic;
}

void p4direct_wheel_open(int pcId)
{
    sWheelPc = isFriend(pcId) ? pcId : HERO;
    sFocusPc = sWheelPc;
    sItem = 0;
}

void p4direct_turn_begins(void)
{
    sFocusPc = HERO;
    sItem = 0;
}

int p4direct_focus_pc(void)
{
    return sFocusPc;
}

int p4direct_wheel_pc(void)
{
    return sWheelPc;
}

void p4direct_boss_view(const float *hero, const float *member, const float *boss, float *eye, float *at)
{
    const float hx = hero[0] - boss[0], hz = hero[2] - boss[2], mx = member[0] - boss[0], mz = member[2] - boss[2];
    const float n = sqrtf((hx * hx + hz * hz) * (mx * mx + mz * mz));
    float c, s, ex, ez, dx, dz;

    if (!(n > 1.0f)) return;
    c = (hx * mx + hz * mz) / n;
    s = (hx * mz - hz * mx) / n;
    ex = eye[0] - hero[0], ez = eye[2] - hero[2];
    dx = at[0] - eye[0], dz = at[2] - eye[2];
    eye[0] = member[0] + ex * c - ez * s;
    eye[2] = member[2] + ex * s + ez * c;
    at[0] = eye[0] + dx * c - dz * s;
    at[2] = eye[2] + dx * s + dz * c;
}

void p4direct_item_chosen(int itemId)
{
    sItemPc = sWheelPc;
    sItem = itemId;
}

int p4direct_item_pc(int pcId, int itemId)
{
    return sItem != 0 && itemId == sItem && pcId == sItemPc ? HERO : pcId;
}

int p4direct_wheel_memory(int aux)
{
    if (sWheelPc == HERO || aux < AUX_FIRST || aux >= AUX_FIRST + AUX_COUNT) return datGetAuxData(aux);
    return sMemory[sWheelPc][aux - AUX_FIRST];
}

void p4direct_wheel_remember(int aux, int value)
{
    if (sWheelPc == HERO || aux < AUX_FIRST || aux >= AUX_FIRST + AUX_COUNT) {
        datSetAuxData(aux, value);
        return;
    }
    sMemory[sWheelPc][aux - AUX_FIRST] = (uint16_t)value;
}

/* The help window's message in the game's message format (BmdHeader): one dialog of two pages, no speaker. The page starts are the game's own codes: F2 08 / F1 3F as every help
 * page has, F3 42 / F3 43 the window's place and size (all "the usual", 400 x 4 lines), F1 04 waits for a press. */
#define PAGE "\xf2\x08\xff\xff\xf1\x3f"
#define PLACE "\xf3\x42\x00\x00\x00\x00\xf3\x43\x00\x00\x01\x01"
#define WAIT "\n\xf1\x04"
static const char kPage1[] = PAGE PLACE "You can also choose what your\nfriends do. In the Tactics Menu,\nset a friend to \"Direct Commands.\"" WAIT;
static const char kPage2[] = PAGE "The Command Menu then opens on\nthat friend's turn, just as it\ndoes on yours." WAIT;

enum { BASE = 0x20, MESSAGE = 0x18, TEXT = MESSAGE + 24 + 4 + 2 * 4 + 4 }; /* offsets in the file count from its table at 0x20 */

static _Alignas(16) unsigned char sWindow[0x200];

static void put(unsigned at, uint32_t v)
{
    memcpy(sWindow + at, &v, sizeof v);
}

void *p4direct_tutorial_window(void)
{
    const unsigned n1 = sizeof kPage1 - 1, n2 = sizeof kPage2; /* the last page keeps its 0 */
    const unsigned speakers = (TEXT + n1 + n2 + 3) & ~3u, relocs = BASE + speakers;

    if (!inEffect() || sWindowShown) {
        sWindowShown = 0;
        return NULL;
    }
    sWindowShown = 1;
    memset(sWindow, 0, sizeof sWindow);
    put(0x00, 7);
    put(0x04, relocs + 3);
    memcpy(sWindow + 0x08, "MSG1", 4);
    put(0x10, relocs);
    put(0x14, 3);
    put(0x18, 1);
    put(0x1c, 0x20000);
    put(BASE + 4, MESSAGE);
    put(BASE + 8, speakers);
    memcpy(sWindow + BASE + MESSAGE, "DIRECT_HELP", 11);
    put(BASE + MESSAGE + 24, 0xffff0002u); /* two pages, no speaker */
    put(BASE + MESSAGE + 28, TEXT);
    put(BASE + MESSAGE + 32, TEXT + n1);
    put(BASE + MESSAGE + 36, n1 + n2);
    memcpy(sWindow + BASE + TEXT, kPage1, n1);
    memcpy(sWindow + BASE + TEXT + n1, kPage2, n2);
    /* where the addresses are: words 4 and 8 (07: two in a row), 0x2c further the first page's (16), the next one (02) */
    memcpy(sWindow + relocs, "\x07\x16\x02", 3);
    return sWindow;
}
