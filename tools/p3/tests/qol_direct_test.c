/* The extra "Direct commands" (include/p4pc/qol_direct.h, src/platform/qol_direct.c): who gets the wheel, what the menu shows, what goes into the friend's record (a save), what a
 * friend's wheel may take, and that nothing of it happens with the extra off.
 *   qol_direct_test */
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "p4pc/qol.h"
#include "p4pc/qol_direct.h"

/* The game, small. */
static int sOn, sAnswer, sTacticsMemory;
static int32_t sAux[128];
static struct { char name[32]; int value; } sKept[4];
static int sWrites, sReadOnly;

int p4qol_on(int id) { return id == P4QOL_DIRECT_COMMANDS && sOn; }
uint32_t datGetScenarioMode(void) { return (uint32_t)sAnswer; }
uint32_t datGetFlag(int32_t bit) { return bit == 391 && sTacticsMemory; }
int32_t datGetAuxData(int32_t i) { return sAux[i]; }
void datSetAuxData(int32_t i, int32_t v) { sAux[i] = v; }

int p4qol_value(const char *name, int fallback)
{
    for (int i = 0; i < 4; i++) if (strcmp(sKept[i].name, name) == 0) return sKept[i].value;
    return fallback;
}

int p4qol_set_value(const char *name, int value)
{
    sWrites++;
    if (sReadOnly) return -1;
    for (int i = 0; i < 4; i++) {
        if (sKept[i].name[0] == 0 || strcmp(sKept[i].name, name) == 0) {
            snprintf(sKept[i].name, sizeof sKept[i].name, "%s", name);
            sKept[i].value = value;
            return 0;
        }
    }
    return -1;
}

enum { FREELY = 1, HEAL = 5, ORGIA = 10, AIGIS = 3, YUKARI = 2, JUNPEI = 5, KOROMARU = 10 };

static void off(void)
{
    sOn = 0;
    p4direct_fight_start();
    for (int pc = 0; pc <= 12; pc++) {
        for (int t = 1; t <= 10; t++) {
            assert(!p4direct_turn(pc, t) && p4direct_shown(pc, t) == t && p4direct_chosen(pc, t) == t);
        }
    }
    assert(!p4direct_offered());
    p4direct_fight_end();
    assert(sWrites == 0);
}

static void chosen(void)
{
    sOn = 1;
    sTacticsMemory = 1;
    p4direct_fight_start();
    assert(p4direct_offered());
    assert(!p4direct_turn(YUKARI, FREELY) && p4direct_shown(YUKARI, FREELY) == FREELY);
    /* the record gets one of the game's own numbers */
    assert(p4direct_chosen(YUKARI, P4DIRECT_TACTIC) == FREELY);
    assert(p4direct_turn(YUKARI, FREELY) && p4direct_shown(YUKARI, FREELY) == P4DIRECT_TACTIC);
    assert(!p4direct_turn(JUNPEI, FREELY));
    /* leaving the menu gives the same number again: he stays on it */
    assert(p4direct_chosen(YUKARI, p4direct_shown(YUKARI, FREELY)) == FREELY && p4direct_turn(YUKARI, FREELY));
    /* another tactic ends it, also when it is Act Freely */
    assert(p4direct_chosen(YUKARI, HEAL) == HEAL && !p4direct_turn(YUKARI, HEAL) && !p4direct_turn(YUKARI, FREELY));
    p4direct_chosen(YUKARI, P4DIRECT_TACTIC);
    assert(p4direct_chosen(YUKARI, FREELY) == FREELY && !p4direct_turn(YUKARI, FREELY));
    /* the hero always has his wheel; he is never on it */
    p4direct_chosen(1, P4DIRECT_TACTIC);
    assert(!p4direct_turn(1, FREELY));
    /* Orgia Mode is the game's: no wheel, and Aigis acts freely after it */
    p4direct_chosen(AIGIS, P4DIRECT_TACTIC);
    assert(p4direct_turn(AIGIS, FREELY) && !p4direct_turn(AIGIS, ORGIA) && p4direct_shown(AIGIS, ORGIA) == ORGIA);
    p4direct_chosen(AIGIS, ORGIA);
    assert(!p4direct_turn(AIGIS, FREELY));
}

/* Whose item is it? The one told to a friend at his wheel is the hero's, for that turn only; everything else he uses is his own. */
static void items(void)
{
    enum { MEDICINE = 4001, GEM = 4027 };

    assert(p4direct_item_pc(1, MEDICINE) == 1 && p4direct_item_pc(YUKARI, MEDICINE) == YUKARI);
    p4direct_wheel_open(YUKARI);
    assert(p4direct_item_pc(YUKARI, MEDICINE) == YUKARI);
    p4direct_item_chosen(MEDICINE);
    assert(p4direct_item_pc(YUKARI, MEDICINE) == 1);
    assert(p4direct_item_pc(YUKARI, GEM) == YUKARI && p4direct_item_pc(JUNPEI, MEDICINE) == JUNPEI && p4direct_item_pc(1, MEDICINE) == 1);
    p4direct_wheel_open(JUNPEI); /* two friends in a row */
    p4direct_item_chosen(GEM);
    assert(p4direct_item_pc(JUNPEI, GEM) == 1 && p4direct_item_pc(YUKARI, MEDICINE) == YUKARI);
    p4direct_turn_begins(); /* the next turn is the game's: his own pockets */
    assert(p4direct_item_pc(JUNPEI, GEM) == JUNPEI);
    p4direct_wheel_open(JUNPEI);
    p4direct_item_chosen(GEM);
    p4direct_wheel_open(JUNPEI); /* taken back, the wheel again */
    assert(p4direct_item_pc(JUNPEI, GEM) == JUNPEI);
}

static void focus(void)
{
    p4direct_wheel_open(YUKARI);
    assert(p4direct_focus_pc() == YUKARI);
    p4direct_turn_begins();
    assert(p4direct_focus_pc() == 1 && p4direct_wheel_pc() == YUKARI);
    p4direct_wheel_open(1);
    assert(p4direct_focus_pc() == 1);
    p4direct_chosen(JUNPEI, P4DIRECT_TACTIC);
}

/* The view keeps its place behind the one who acts: same distance and side to him, same height, and the boss at the same angle in the picture. */
static void bossView(void)
{
    const float boss[3] = {0, 300, -500}, hero[3] = {0, 80, 500}, left[3] = {-600, 75, 300};
    float eye[3] = {60, 120, 760}, at[3] = {50, 125, 660}, e0[3] = {60, 120, 760}, a0[3] = {50, 125, 660};
    const float *who[2] = {hero, left};

    for (int i = 0; i < 2; i++) {
        float d, fwd[2], toBoss[2], cross, side;

        memcpy(eye, e0, sizeof eye), memcpy(at, a0, sizeof at);
        p4direct_boss_view(hero, who[i], boss, eye, at);
        d = hypotf(eye[0] - who[i][0], eye[2] - who[i][2]);
        assert(fabsf(d - hypotf(60, 260)) < 0.1f && eye[1] == 120 && at[1] == 125);
        assert(fabsf(hypotf(at[0] - eye[0], at[2] - eye[2]) - hypotf(10, 100)) < 0.1f);
        fwd[0] = at[0] - eye[0], fwd[1] = at[2] - eye[2];
        toBoss[0] = boss[0] - who[i][0], toBoss[1] = boss[2] - who[i][2];
        cross = (fwd[0] * toBoss[1] - fwd[1] * toBoss[0]) / (hypotf(fwd[0], fwd[1]) * hypotf(toBoss[0], toBoss[1]));
        side = (-10.0f * -1000.0f - -100.0f * 0.0f) / (hypotf(10, 100) * 1000.0f);
        assert(fabsf(cross - side) < 0.001f);
        assert(fwd[0] * toBoss[0] + fwd[1] * toBoss[1] > 0);
        if (i == 0) assert(fabsf(eye[0] - 60) < 0.01f && fabsf(at[2] - 660) < 0.01f); /* the hero's own view stays */
    }
}

/* The help window read as the game reads a message file (itfMesManager.c, primitive.c 0x0035AC90): its addresses fixed up, two pages, each ending in a wait for a press. */
static uint32_t word(const unsigned char *p) { uint32_t v; memcpy(&v, p, 4); return v; }

static void window(void)
{
    unsigned char *w = p4direct_tutorial_window(), fixed[0x200];
    const unsigned char *r;
    unsigned at = 0, seen = 0, pages[2];

    assert(w != NULL && p4direct_tutorial_window() == NULL);
    assert(memcmp(w + 8, "MSG1", 4) == 0 && word(w + 0x18) == 1 && w[0x1c] == 0 && word(w + 4) == word(w + 0x10) + word(w + 0x14) && word(w + 4) <= 0x200);
    memcpy(fixed, w, sizeof fixed);
    for (r = w + word(w + 0x10); r < w + word(w + 4); r++) {
        unsigned n = 1, step = *r >> 1;

        if ((*r & 7) == 7) n = (*r >> 3) + 2, step = 1;
        else assert((*r & 1) == 0);
        while (n--) {
            uint32_t v;

            at += 4 * step;
            v = word(w + 0x20 + at) + 0x1000;
            memcpy(fixed + 0x20 + at, &v, 4);
            seen++;
        }
    }
    assert(seen == 4 && word(fixed + 0x24) == 0x1018 && word(fixed + 0x28) >= 0x1000);
    at = word(fixed + 0x24) - 0x1000 + 0x20;
    assert(strcmp((char *)fixed + at, "DIRECT_HELP") == 0 && fixed[at + 24] == 2 && fixed[at + 26] == 0xff);
    for (int i = 0; i < 2; i++) pages[i] = word(fixed + at + 28 + 4 * (unsigned)i) - 0x1000 + 0x20;
    assert(memcmp(w + pages[0], "\xf2\x08\xff\xff\xf1\x3f\xf3\x42", 8) == 0 && memcmp(w + pages[1], "\xf2\x08\xff\xff\xf1\x3f", 6) == 0);
    assert(memcmp(w + pages[1] - 3, "\n\xf1\x04", 3) == 0);
    assert(word(w + at + 36) == pages[1] - pages[0] + strlen("\xf2\x08\xff\xff\xf1\x3f") + strlen((char *)w + pages[1] + 6) + 1);
    /* no line is longer than the longest (38) in the game's own window of this size, the one about the analysis */
    for (unsigned k = pages[0], n = 0; k < word(w + 0x10); k++) {
        if (w[k] >= 0xf0) k += 2u * (w[k] & 15u) - 1u, n = 0;
        else if (w[k] == '\n' || w[k] == 0) n = 0;
        else assert(++n <= 38);
    }
    sOn = 0;
    assert(p4direct_tutorial_window() == NULL);
    sOn = 1;
}

static void remembered(void)
{
    /* the game keeps tactics between fights: so do we, per story */
    sTacticsMemory = 1;
    p4direct_fight_end();
    assert(sWrites == 1);
    p4direct_fight_start();
    assert(p4direct_turn(JUNPEI, FREELY));
    p4direct_fight_end();
    assert(sWrites == 1); /* nothing new, nothing written */
    sAnswer = 1;
    p4direct_fight_start();
    assert(!p4direct_turn(JUNPEI, FREELY));
    sAnswer = 0;
    /* off and on again in the middle of a game: he is still on it */
    p4direct_fight_start();
    sOn = 0;
    assert(!p4direct_turn(JUNPEI, FREELY) && p4direct_chosen(JUNPEI, FREELY) == FREELY);
    sOn = 1;
    assert(p4direct_turn(JUNPEI, FREELY));
    /* the game forgets them: so do we */
    sTacticsMemory = 0;
    p4direct_fight_end();
    assert(!p4direct_turn(JUNPEI, FREELY));
    p4direct_chosen(JUNPEI, P4DIRECT_TACTIC);
    p4direct_fight_start();
    assert(!p4direct_turn(JUNPEI, FREELY));
    /* turned on again: the choice from before does not come back, in the settings neither */
    sTacticsMemory = 1;
    p4direct_fight_start();
    assert(!p4direct_turn(JUNPEI, FREELY) && p4qol_value("direct_friends", -1) == 0);
    /* a settings file that cannot be written: the next fight knows it all the same */
    sReadOnly = 1;
    p4direct_chosen(YUKARI, P4DIRECT_TACTIC);
    p4direct_fight_end();
    p4direct_fight_start();
    assert(p4direct_turn(YUKARI, FREELY) && p4qol_value("direct_friends", -1) == 0);
    sReadOnly = 0;
    sTacticsMemory = 0;
    p4direct_fight_end();
}

static void wheel(void)
{
    p4direct_wheel_open(1);
    assert(p4direct_wheel_pc() == 1);
    p4direct_wheel_remember(0x31, 33);
    assert(sAux[0x31] == 33 && p4direct_wheel_memory(0x31) == 33);
    p4direct_wheel_open(YUKARI);
    assert(p4direct_wheel_pc() == YUKARI);
    assert(p4direct_wheel_memory(0x31) == 0);
    p4direct_wheel_remember(0x31, 44);
    assert(sAux[0x31] == 33 && p4direct_wheel_memory(0x31) == 44); /* the hero's cursor (it is part of a save) stays his */
    p4direct_wheel_open(KOROMARU);
    assert(p4direct_wheel_memory(0x31) == 0);
    p4direct_wheel_open(YUKARI);
    assert(p4direct_wheel_memory(0x31) == 44);
    p4direct_wheel_open(1);
    assert(p4direct_wheel_pc() == 1 && p4direct_wheel_memory(0x31) == 33);
}

int main(void)
{
    off();
    chosen();
    items();
    focus();
    bossView();
    window();
    remembered();
    wheel();
    puts("PASS Direct commands");
    return 0;
}
