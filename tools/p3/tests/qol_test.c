/* The extras' switches (include/p4pc/qol.h, src/platform/qol.c): every one is off until something turns it on, what turns it on, and where it is in effect.
 *   qol_test <writable settings file> */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "config/p4cfg.h"
#include "p4pc/os.h"
#include "p4pc/qol.h"

static uint32_t sScenario; /* the game's: 0 The Journey, 1 The Answer */
static int sHeld;

uint32_t datGetScenarioMode(void)
{
    return sScenario;
}

static int held(void)
{
    return sHeld;
}

static void file(const char *text)
{
    p4cfg_parse_text(text);
    p4qol_reload();
}

static int onCount(void)
{
    int n = 0;

    for (int i = 0; i < P4QOL_COUNT; i++) n += p4qol_on(i) != 0;
    return n;
}

static int settingCount(void)
{
    int n = 0;

    for (int i = 0; i < P4QOL_COUNT; i++) n += p4qol_setting(i) != 0;
    return n;
}

static void table(void)
{
    for (int i = 0; i < P4QOL_COUNT; i++) {
        const P4QolInfo *q = p4qol_info(i);

        assert(q != NULL && q->key != NULL && q->name != NULL && q->help != NULL);
        assert(q->story != 0 && (q->story & ~(unsigned)(P4QOL_JOURNEY | P4QOL_ANSWER)) == 0);
        assert(strlen(q->name) <= 17 && strlen(q->help) <= 105);
        for (const char *c = q->name; *c; c++) assert(*c >= ' ' && *c < 127);
        for (const char *c = q->help; *c; c++) assert(*c >= ' ' && *c < 127);
        for (int j = 0; j < i; j++) assert(strcmp(p4qol_info(j)->key, q->key) != 0);
    }
    assert(p4qol_info(-1) == NULL && p4qol_info(P4QOL_COUNT) == NULL);
    assert(p4qol_on(-1) == 0 && p4qol_on(P4QOL_COUNT) == 0);
}

static void offByDefault(void)
{
    /* no file at all */
    file("");
    for (sScenario = 0; sScenario <= 1; sScenario++) assert(onCount() == 0 && settingCount() == 0);
    /* the file a player's first run writes */
    file(p4cfg_template());
    for (sScenario = 0; sScenario <= 1; sScenario++) assert(onCount() == 0 && settingCount() == 0);
    /* a file that names them all 0 */
    file("[extras]\ndirect_commands = 0\nquick_travel = 0\nchoose_skills = 0\nequip_all = 0\nnever_tired = 0\nshared_exp = 0\nhighest_floor = 0\nnight_shops = 0\n");
    assert(onCount() == 0 && settingCount() == 0);
    sScenario = 0;
}

static void turnedOn(void)
{
    for (int i = 0; i < P4QOL_COUNT; i++) {
        char text[128];

        snprintf(text, sizeof text, "[extras]\n%s = 1\n", p4qol_info(i)->key);
        file(text);
        for (sScenario = 0; sScenario <= 1; sScenario++) {
            const int part = (p4qol_info(i)->story & (sScenario ? P4QOL_ANSWER : P4QOL_JOURNEY)) != 0;

            for (int j = 0; j < P4QOL_COUNT; j++) {
                assert(p4qol_setting(j) == (j == i));
                assert(p4qol_on(j) == (j == i && part));
            }
        }
    }
    sScenario = 0;
    assert(p4qol_info(P4QOL_NIGHT_SHOPS)->story == P4QOL_JOURNEY); /* The Answer has no town */
}

static void heldBack(void)
{
    file("[extras]\nnever_tired = 1\nshared_exp = 1\n");
    assert(onCount() == 2);
    p4qol_set_blocker(held);
    assert(onCount() == 2);
    sHeld = 1;
    assert(onCount() == 0 && settingCount() == 2);
    sHeld = 0;
    assert(onCount() == 2);
    p4qol_set_blocker(NULL);
}

static void environment(void)
{
    p4_os_setenv("P4PC_EXTRAS", "never_tired, shared_exp", 1);
    file("[extras]\nnight_shops = 1\n");
    assert(p4qol_locked());
    assert(p4qol_setting(P4QOL_NEVER_TIRED) && p4qol_setting(P4QOL_SHARED_EXP) && settingCount() == 2);
    assert(p4qol_set(P4QOL_NEVER_TIRED, 0) != 0 && p4qol_setting(P4QOL_NEVER_TIRED));
    p4_os_setenv("P4PC_EXTRAS", "all", 1);
    file("");
    assert(settingCount() == P4QOL_COUNT);
    p4_os_setenv("P4PC_EXTRAS", "none", 1);
    file("[extras]\nnever_tired = 1\n");
    assert(settingCount() == 0);
    p4_os_setenv("P4PC_EXTRAS", "never_tired_x,x_never_tired,never", 1);
    file("");
    assert(settingCount() == 0);
    p4_os_setenv("P4PC_EXTRAS", "", 1);
    file("[extras]\nnever_tired = 1\n");
    assert(!p4qol_locked() && settingCount() == 1);
}

static void written(const char *path)
{
    FILE *f = fopen(path, "wb");

    assert(f != NULL);
    fputs("# mine\n[video]\nfullscreen = 1\n", f);
    fclose(f);
    p4_os_setenv("P4PC_CONFIG", path, 1);
    p4cfg_clear();
    p4cfg_load();
    p4qol_reload();
    assert(settingCount() == 0);
    assert(p4qol_set(P4QOL_SHARED_EXP, 1) == 0 && p4qol_setting(P4QOL_SHARED_EXP) && p4qol_on(P4QOL_SHARED_EXP));
    assert(p4qol_set_value("remembered", 37) == 0);
    p4cfg_clear();
    p4cfg_load();
    p4qol_reload();
    assert(p4qol_setting(P4QOL_SHARED_EXP) && settingCount() == 1);
    assert(p4qol_value("remembered", 0) == 37 && p4qol_value("never_written", -4) == -4);
    assert(p4cfg_int("video.fullscreen", 0) == 1); /* the rest of the file stays */
    assert(p4qol_set(P4QOL_SHARED_EXP, 0) == 0);
    p4cfg_clear();
    p4cfg_load();
    p4qol_reload();
    assert(settingCount() == 0);
    /* no file: nothing can be turned on */
    p4_os_setenv("P4PC_CONFIG", "none", 1);
    p4cfg_clear();
    p4cfg_load();
    p4qol_reload();
    assert(p4qol_set(P4QOL_SHARED_EXP, 1) != 0 && !p4qol_setting(P4QOL_SHARED_EXP));
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    p4_os_setenv("P4PC_EXTRAS", "", 1);
    p4_os_setenv("P4PC_CONFIG", "none", 1);
    table();
    offByDefault();
    turnedOn();
    heldBack();
    environment();
    written(argv[1]);
    puts("qol_test: ok");
    return 0;
}
