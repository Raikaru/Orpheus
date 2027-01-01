/* Whose run it is and where its saves go (p4cfg_player_run, p4iso_prepare, p4save_default_card), with no disc and no game: the disc check is stood in for,
 * everything else is the port's code. `savedir_test WORK SCENARIO`, one scenario a process, WORK a throwaway folder that does not hold them yet.
 *
 * The settings folder is redirected into WORK: XDG_DATA_HOME, and on Windows RECOMPLAUNCHER_DATA (SDL asks Windows for %APPDATA%, not the environment).
 * The scenarios are the list at the end of .github/actions/build/test.sh. `savedir_test WORK SCENARIO appdata` leaves the real %APPDATA% in place: only for a throwaway Wine prefix, never for an account with saves. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <direct.h>
#include <sys/utime.h>
#else
#include <sys/stat.h>
#include <unistd.h>
#include <utime.h>
#endif

#include <SDL3/SDL.h>

#include "../files/disc_check.h"
#include "../files/mods_folder.h"
#include "../files/reloaded.h"
#include "p4cfg.h"
#include "p4iso.h"
#include "p4pc/hostpath.h"
#include "p4pc/os.h"
#include "p4pc/save_import.h"

int p4save_default_card(char *card, size_t cap); /* src/platform/memcard/import_entry.c */

/* stand-ins: the disc is a small file of this test, the mods and the import are not asked for */
int p4_disc_check(FILE *fp, P4DiscReport *report)
{
    memset(report, 0, sizeof *report);
    report->exe_offset = 0;
    report->exe_size = 16;
    return fp != NULL ? 0 : -1;
}
int p3gate_safe(void) { return 0; }
int p4reloaded_injected(void) { return 0; }
static const char *aemulusText; /* what the mods of this scenario have to say (p4iso_mods_notices) */
int p4mods_aemulus_notice(const char *dir, char *message, size_t cap)
{
    (void)dir;
    return aemulusText != NULL ? snprintf(message, cap, "%s", aemulusText) : 0;
}
const P4ReloadedPlan *p4reloaded_plan(void) { return NULL; }
int p4reloaded_notice(const P4ReloadedPlan *plan, char *message, size_t cap) { (void)plan; (void)message; (void)cap; return 0; }
int p4save_import(const char *source, const char *card, int slot, char *message, size_t cap)
{
    (void)source; (void)card; (void)slot; (void)message; (void)cap;
    return -1;
}

static int failures;
#define CHECK(c, what)                                                      \
    do {                                                                    \
        if (!(c)) {                                                         \
            failures++;                                                     \
            printf("savedir_test: FAIL line %d: %s\n", __LINE__, what);     \
        }                                                                   \
    } while (0)

/* stands for the player's windows (SDL's own is replaced by this one): how many the last start showed, what they said, and on which window */
static int boxes, offWindow;
static char boxText[16384];
static SDL_Window *gameWindow, *boxParent;
static int unseen; /* the next starts have a window nobody sees */
bool SDLCALL SDL_ShowSimpleMessageBox(SDL_MessageBoxFlags flags, const char *title, const char *message, SDL_Window *window)
{
    const size_t n = strlen(boxText);
    (void)flags; (void)title;
    boxes++;
    boxParent = window;
    offWindow += window == NULL || window != gameWindow;
    snprintf(boxText + n, sizeof boxText - n, "%s\n", message);
    return true;
}

static void set(const char *name, const char *value) { (void)p4_os_setenv(name, value, 1); }

static void unset(const char *name)
{
#ifdef _WIN32
    (void)p4_os_setenv(name, "", 1); /* Windows: an empty value removes the variable */
#else
    unsetenv(name);
#endif
}

static void forward(char *s)
{
    for (; *s; s++) {
        if (*s == '\\') *s = '/';
    }
}

static int same(const char *a, const char *b)
{
    char x[2048], y[2048];

    snprintf(x, sizeof x, "%s", a);
    snprintf(y, sizeof y, "%s", b);
    forward(x);
    forward(y);
    /* Windows: an extended-length path names the same folder */
    return strcmp(strncmp(x, "//?/", 4) ? x : x + 4, strncmp(y, "//?/", 4) ? y : y + 4) == 0;
}

static void folders(const char *path)
{
    char p[2048];

    snprintf(p, sizeof p, "%s", path);
    forward(p);
    for (char *c = p + 1; *c; c++) {
        if (*c == '/') {
            *c = '\0';
            (void)p4_host_mkdir(p);
            *c = '/';
        }
    }
    (void)p4_host_mkdir(p);
}

static void put(const char *path, const char *text)
{
    char dir[2048];
    FILE *f;

    snprintf(dir, sizeof dir, "%s", path);
    forward(dir);
    *strrchr(dir, '/') = '\0';
    folders(dir);
    f = p4_host_fopen(path, "wb");
    if (f == NULL) {
        printf("savedir_test: cannot write %s\n", path);
        exit(2);
    }
    fputs(text, f);
    fclose(f);
}

/* when a save was written: day `day` of a calendar of this test */
static void age(const char *path, int day)
{
    const long long t = 1600000000LL + day * 86400LL;
#ifdef _WIN32
    struct _utimbuf when;
    wchar_t wide[2048];
    when.actime = when.modtime = t;
    if (p4_host_wide(path, wide, 2048) || _wutime(wide, &when)) {
#else
    struct utimbuf when;
    when.actime = when.modtime = (time_t)t;
    if (utime(path, &when)) {
#endif
        printf("savedir_test: cannot date %s\n", path);
        exit(2);
    }
}

static int holds(const char *path, const char *text)
{
    static char got[65536];
    FILE *f = p4_host_fopen(path, "rb");
    size_t n;

    if (f == NULL) return 0;
    n = fread(got, 1, sizeof got - 1, f);
    fclose(f);
    got[n] = '\0';
    return text == NULL || strstr(got, text) != NULL;
}

/* the test could not set itself up */
static void die(const char *step)
{
    printf("savedir_test: cannot %s\n", step);
    exit(2);
}

/* a file under `root`, made with the folders on the way */
static void file(const char *root, const char *rel, const char *text)
{
    char path[2048];

    snprintf(path, sizeof path, "%s/%s", root, rel);
    put(path, text);
}

#define GEN "g0000000000000001-00000000000000ff"
#define CARD "orpheus-managed/v1/experimental/mc0"

/* a save on a mod's own card (docs/p3/MANAGED-SAVES.md): the slot's `current` and one generation with the game's files, written on day `day` */
static void managedSave(const char *root, int day)
{
    char path[2048];

    file(root, CARD "/journey-00/current", "the switch");
    file(root, CARD "/journey-00/" GEN "/orpheus.manifest", "the manifest");
    file(root, CARD "/journey-00/" GEN "/BASLUS-21621Save0", "the mod's card save");
    snprintf(path, sizeof path, "%s/" CARD "/journey-00/" GEN "/BASLUS-21621Save0", root);
    age(path, day);
}

static int managedHolds(const char *root)
{
    char path[2048];

    snprintf(path, sizeof path, "%s/" CARD "/journey-00/" GEN "/BASLUS-21621Save0", root);
    return holds(path, "the mod's card save");
}

static void enter(const char *folder)
{
#ifdef _WIN32
    wchar_t wide[2048];
    if (p4_host_wide(folder, wide, 2048) || _wchdir(wide)) die("enter a folder");
#else
    if (chdir(folder)) die("enter a folder");
#endif
}

/* One start of the game from `folder`, as a new process would see it (the settings read again, no save folder named unless `named`): where its saves are. */
static const char *start(const char *folder, const char *named)
{
    char elf[1100];

    enter(folder);
    unset("P4PC_SAVE_DIR");
    if (named != NULL) set("P4PC_SAVE_DIR", named);
    p4cfg_clear();
    boxes = offWindow = 0;
    boxText[0] = '\0';
    gameWindow = NULL;
    CHECK(p4iso_prepare(elf, sizeof elf) == 0, "p4iso_prepare failed");
    if (aemulusText != NULL) p4iso_mods_notices("the mods folder", NULL, 0); /* as src/loader.c, before there is a window */
    gameWindow = SDL_CreateWindow("game", 64, 64, unseen ? SDL_WINDOW_HIDDEN : 0); /* as the game does, after its settings */
    if (gameWindow == NULL) die("make a window");
    p4cfg_show_notices(gameWindow);
    CHECK(offWindow == 0, "a window that is not on top of the game's");
    SDL_DestroyWindow(gameWindow);
    fflush(stderr);
    return p4_host_getenv("P4PC_SAVE_DIR");
}

#define SAVES_AT(got, want) savesAt(__LINE__, (got), (want))
static void savesAt(int line, const char *got, const char *want)
{
    if (got == NULL || !same(got, want)) {
        failures++;
        printf("savedir_test: FAIL line %d: saves go to %s, not to %s\n", line, got != NULL ? got : "p4pc_save in the current folder", want);
    }
}

/* --import-save typed in `folder`: the card it writes is the one of `root` */
#define IMPORTS_TO(folder, root) importsTo(__LINE__, (folder), (root))
static void importsTo(int line, const char *folder, const char *root)
{
    char card[2048] = "", want[2048];

    enter(folder);
    unset("P4PC_SAVE_DIR");
    p4cfg_clear();
    snprintf(want, sizeof want, "%s", root);
    (void)p4_os_extended_path(want, sizeof want); /* as the port does: Windows writes the long form of the folder */
    strncat(want, "/mc0", sizeof want - strlen(want) - 1);
    if (p4save_default_card(card, sizeof card) != 0 || !same(card, want)) {
        failures++;
        printf("savedir_test: FAIL line %d: --import-save writes %s, not %s\n", line, card, want);
    }
    fflush(stderr);
}

int main(int argc, char **argv)
{
    static const char *const kClear[] = {"P4PC_UNATTENDED", "P4PC_TURBO", "P4PC_VIRTUAL_CLOCK", "P4PC_HIDDEN_WINDOW", "P4PC_AUTOPRESS", "P4PC_AUTOPRESS_NEWGAME",
                                         "P4PC_AUTOPRESS_LOAD", "P4PC_CAPTURE_FRAMES", "P4PC_CAPTURE_STATE", "P4PC_START_BATTLE", "P4PC_START_MENU", "P4PC_CONFIG",
                                         "P4PC_WALK_SCRIPT", "P4PC_BATTLE_DRIVER", "P4PC_TITLE_FRAME", "P4PC_SAVE_DIR", "P4PC_MODS_PROFILE", "P4PC_SETTINGS_TEST",
                                         "SDL_AUDIODRIVER", "SDL_VIDEODRIVER", "RECOMPLAUNCHER_DATA"};
    char base[1024], game[1100], other[1100], data[1100], disc[1100], log[1100], old_save[1400], new_save[1400], old_root[1300], normal[1300], ini[1300], line[2600];
    const char *name, *root;
    char *pref;
    int appdata = argc > 3 && !strcmp(argv[3], "appdata"), seededOld = 0, seededNew = 0;

    if (argc < 3) {
        fprintf(stderr, "usage: savedir_test WORK SCENARIO [appdata]\n");
        return 2;
    }
    name = argv[2];
    for (size_t i = 0; i < sizeof kClear / sizeof kClear[0]; i++) unset(kClear[i]);
    snprintf(base, sizeof base, "%s/%s", argv[1], name);
    snprintf(game, sizeof game, "%s/game \xc3\xa9 #2 ;x", base); /* a folder name outside ASCII, with what starts a comment in the settings */
    snprintf(other, sizeof other, "%s/another start folder", base);
    snprintf(data, sizeof data, "%s/data", base);
    snprintf(disc, sizeof disc, "%s/disc.iso", base);
    snprintf(log, sizeof log, "%s/log.txt", base);
    folders(game);
    folders(other);
    folders(data);
    put(disc, "not a disc, 16+ bytes\n");
    set("XDG_DATA_HOME", data);
#ifdef _WIN32
    if (!appdata) set("RECOMPLAUNCHER_DATA", data);
#else
    (void)appdata;
#endif
    set("P4PC_ISO", disc);
    enter(game);
    if (p4_host_freopen(log, "w", stderr) == NULL) die("write the log");
    SDL_SetHint(SDL_HINT_VIDEO_DRIVER, "dummy");
    if (!SDL_InitSubSystem(SDL_INIT_VIDEO)) die("start video");

    pref = p4cfg_pref_dir();
    if (pref == NULL) die("find the settings folder");
    snprintf(normal, sizeof normal, "%ssave", pref);
    snprintf(ini, sizeof ini, "%sorpheus.ini", pref);
#ifndef _WIN32
    snprintf(line, sizeof line, "%s/Orpheus/Persona3FES/", data);
    CHECK(same(pref, line), "the settings folder is not .../Orpheus/Persona3FES");
#endif
    SDL_free(pref);
    {
        char *now = SDL_GetCurrentDirectory();
        if (now == NULL) die("name the current folder");
        snprintf(old_root, sizeof old_root, "%sp4pc_save", now);
        SDL_free(now);
    }
    snprintf(old_save, sizeof old_save, "%s/mc0/BASLUS-21621Save0/BASLUS-21621Save0", old_root);
    snprintf(new_save, sizeof new_save, "%s/mc0/BASLUS-21621Save1/BASLUS-21621Save1", normal);
    if (!strcmp(name, "old-answer")) snprintf(old_save, sizeof old_save, "%s/mc1/BASLUS-21621SaveG3/BASLUS-21621SaveG3", old_root);
#define OLD_SAVE(day) (put(old_save, "the old place's save"), age(old_save, (day)), seededOld = 1) /* or saved again that day */
#define NEW_SAVE(day) (put(new_save, "the usual place's save"), age(new_save, (day)), seededNew = 1)
#define KEPT() holds(ini, "\nsave_dir = ")
#define BOX_NAMES(a, b) (boxes == 1 && strstr(boxText, (a)) != NULL && strstr(boxText, (b)) != NULL)

    if (!strcmp(name, "audio") || !strcmp(name, "plain")) {
        if (name[0] == 'a') set("SDL_AUDIODRIVER", "pulseaudio"); /* a player's own */
        CHECK(p4cfg_player_run(), "a player's run is taken for a test run");
        SAVES_AT(start(game, NULL), normal);
        CHECK(holds(ini, "[video]"), "no settings file in the settings folder");
        CHECK(!KEPT() && boxes == 0 && !holds(log, "p3pc: saves:"), "a fresh player was told of, or given, an old folder");
    } else if (!strcmp(name, "switch")) {
        set("P4PC_UNATTENDED", "1"); /* alone: the switch itself makes the run a test run */
        CHECK(!p4cfg_player_run(), "the test switch does not make the run a test run");
        CHECK(start(game, NULL) == NULL, "a test run was given the player's save folder");
        CHECK(!holds(ini, NULL), "a test run wrote the player's settings file");
    } else if (!strcmp(name, "old-audio") || !strcmp(name, "old-plain") || !strcmp(name, "old-answer")) {
        if (strcmp(name, "old-plain")) set("SDL_AUDIODRIVER", "pulseaudio");
        OLD_SAVE(1);
        SAVES_AT(start(game, NULL), old_root);
        IMPORTS_TO(game, old_root);
        snprintf(line, sizeof line, "\nsave_dir = %s", old_root);
        CHECK(holds(ini, line), "the choice is not in the settings");
        CHECK(holds(log, old_root) && boxes == 0, "one place has saves: the log names it, no window");
    } else if (!strcmp(name, "both")) {
        OLD_SAVE(200);
        NEW_SAVE(10);
        SAVES_AT(start(game, NULL), normal); /* no choice by date */
        CHECK(BOX_NAMES(normal, old_root) && strstr(boxText, "In use:") != NULL && strstr(boxText, ini) != NULL,
              "the window does not name both folders, the one in use and the settings file");
        CHECK(!KEPT() && holds(log, old_root), "a choice was written, or the log does not name the other folder");
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0, "said again at the next start");
        NEW_SAVE(-1000); /* an imported save keeps its old date */
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0, "a save with an old date brings it back");
        OLD_SAVE(400); /* that folder has a newer one */
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(normal, old_root), "newer saves in that folder are not said again");
    } else if (!strcmp(name, "both-unseen")) {
        OLD_SAVE(200);
        NEW_SAVE(10);
        unseen = 1;
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0 && holds(log, "not on the screen") && !holds(ini, "save_told"), "a window nobody sees was opened, or counts as told");
        unseen = 0;
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 1, "the player is not told at the next start");
    } else if (!strcmp(name, "older")) {
        SAVES_AT(start(other, NULL), normal); /* a mod manager's folder, first: one save there */
        NEW_SAVE(200);
        OLD_SAVE(10);
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(normal, old_root), "older saves in another folder are not mentioned");
        CHECK(holds(log, old_root), "the log does not name them");
    } else if (!strcmp(name, "future")) {
        OLD_SAVE(20000);
        NEW_SAVE(10);
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 1, "saves dated in the future are not mentioned");
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0, "a date in the future brings it back");
        OLD_SAVE(30); /* saved there again, the clock right this time */
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 1, "a date in the future hides the saves made after it");
    } else if (!strcmp(name, "empty")) {
        snprintf(line, sizeof line, "%s/mc0/BASLUS-21621Save0", old_root);
        folders(line);
        snprintf(line, sizeof line, "%s/mc0/notes.txt", old_root);
        put(line, "not a save");
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && boxes == 0 && !holds(log, "p3pc: saves:"), "a folder without a save counts");
    } else if (!strcmp(name, "managed-old")) {
        /* only saves on a mod's own card, all in the old folder */
        set("SDL_AUDIODRIVER", "pulseaudio");
        managedSave(old_root, 1);
        SAVES_AT(start(game, NULL), old_root);
        snprintf(line, sizeof line, "\nsave_dir = %s", old_root);
        CHECK(holds(ini, line) && holds(log, old_root) && boxes == 0, "the choice is not in the settings and the log");
        SAVES_AT(start(other, NULL), old_root);
        CHECK(managedHolds(old_root), "the save changed or is gone");
    } else if (!strcmp(name, "managed-newer")) {
        /* an old story save in the old folder, newer saves on a mod's card in the usual one */
        OLD_SAVE(10);
        managedSave(normal, 200);
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && BOX_NAMES(normal, old_root), "the usual folder's own saves do not count");
        CHECK(managedHolds(normal), "the save changed or is gone");
    } else if (!strcmp(name, "managed-story")) {
        /* saves on a mod's card in the old folder, a story save in the usual one */
        set("SDL_AUDIODRIVER", "pulseaudio");
        managedSave(old_root, 200);
        NEW_SAVE(10);
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && BOX_NAMES(normal, old_root), "the saves in the old folder are not mentioned");
        CHECK(managedHolds(old_root), "the save changed or is gone");
    } else if (!strcmp(name, "managed-both")) {
        OLD_SAVE(100);
        NEW_SAVE(100);
        managedSave(old_root, 50);
        managedSave(normal, 50);
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && BOX_NAMES(normal, old_root), "the other folder is not mentioned");
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0, "said again at the next start");
        managedSave(old_root, 300); /* played on there, on the mod's card only */
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(normal, old_root), "a newer save on the mod's card is not said");
        CHECK(managedHolds(old_root) && managedHolds(normal), "a save changed or is gone");
    } else if (!strcmp(name, "managed-nothing")) {
        /* everything that lies around such a card and is no save: none of it may count */
        snprintf(line, sizeof line, "%s/" CARD "/journey-00/" GEN, old_root);
        folders(line);
        file(old_root, CARD "/journey-01/current", "the switch, no generation");
        file(old_root, CARD "/journey-02/journal", "a save that never finished");
        file(old_root, CARD "/journey-02/current.next", "a temporary file");
        file(old_root, CARD "/journey-02/" GEN "/BASLUS-21621Save2", "a generation still being written");
        file(old_root, CARD "/journey-03/current", "the switch");
        file(old_root, CARD "/journey-03/" GEN "/BASLUS-21621Save3", "");
        file(old_root, CARD "/journey-04/current", "the switch");
        file(old_root, CARD "/journey-04/" GEN "/icon.sys", "an icon");
        file(old_root, CARD "/journey-04/" GEN "/orpheus.parts", "a mod's parts");
        file(old_root, "orpheus-managed/v1/experimental/profile/p1.profile", "no card");
        file(old_root, "orpheus-managed/v1/notes", "a file where a folder is expected");
        file(old_root, "orpheus-managed/v1/a/b/c/d/current", "too deep");
        file(old_root, "orpheus-managed/v1/a/b/c/d/" GEN "/BASLUS-21621Save0", "too deep");
        file(normal, "orpheus-managed/v1", "a file instead of the folder");
#ifndef _WIN32
        if (geteuid() != 0) { /* root reads it anyway */
            file(old_root, CARD "/journey-05/current", "the switch");
            file(old_root, CARD "/journey-05/" GEN "/BASLUS-21621Save5", "cannot be read");
            snprintf(line, sizeof line, "%s/" CARD "/journey-05/" GEN, old_root);
            if (chmod(line, 0)) die("close a folder");
        }
#endif
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && boxes == 0 && !holds(log, "p3pc: saves:"), "something that is no save counts");
#ifndef _WIN32
        if (geteuid() != 0 && chmod(line, 0700)) die("open the folder again");
#endif
    } else if (!strcmp(name, "named")) {
        OLD_SAVE(1);
        snprintf(line, sizeof line, "%s/mine", base);
        root = start(game, line);
        SAVES_AT(root, line);
        CHECK(!KEPT() && boxes == 0, "P4PC_SAVE_DIR was not left alone");
    } else if (!strcmp(name, "moddev")) {
        OLD_SAVE(1);
        set("P4PC_MODS_PROFILE", "dev");
        SAVES_AT(start(game, NULL), normal);
        CHECK(!KEPT() && boxes == 0, "a developer's mod run took the player's old card");
    } else if (!strcmp(name, "kept")) {
        OLD_SAVE(100);
        SAVES_AT(start(game, NULL), old_root);
        NEW_SAVE(10); /* something older turned up in the usual folder */
        SAVES_AT(start(other, NULL), old_root);
        CHECK(BOX_NAMES(old_root, normal), "saves in the usual folder are not mentioned");
        SAVES_AT(start(other, NULL), old_root);
        CHECK(boxes == 0, "said again at the next start");
        NEW_SAVE(200); /* the older version, without the variable, saved there */
        SAVES_AT(start(other, NULL), old_root);
        CHECK(BOX_NAMES(old_root, normal), "a newer save in the usual folder is hidden without a word");
        CHECK(p4cfg_set_str("game.save_dir", "save") == 0 && holds(ini, "\nsave_dir = save") && !holds(ini, "p4pc_save"),
              "rewriting the line leaves the tail of a folder with # in it");
    } else if (!strcmp(name, "kept-import")) {
        OLD_SAVE(1);
        SAVES_AT(start(game, NULL), old_root);
        IMPORTS_TO(other, old_root);
        SAVES_AT(start(game, NULL), old_root);
    } else if (!strcmp(name, "import-first")) {
        OLD_SAVE(1);
        IMPORTS_TO(game, old_root);
        SAVES_AT(start(other, NULL), old_root);
    } else if (!strcmp(name, "import-both")) {
        OLD_SAVE(200);
        NEW_SAVE(10);
        IMPORTS_TO(game, normal);
        CHECK(!KEPT() && boxes == 0 && !holds(ini, "save_told"), "--import-save made the choice for the player, or told him");
        CHECK(holds(log, old_root), "--import-save does not name the other folder");
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 1, "the next start does not tell the player");
    } else if (!strcmp(name, "kept-hand")) {
        OLD_SAVE(200);
        NEW_SAVE(10);
        snprintf(line, sizeof line, "[game]\nsave_dir = %s\n", old_root);
        put(ini, line);
        SAVES_AT(start(other, NULL), old_root);
        CHECK(BOX_NAMES(old_root, normal), "saves in the usual folder are not mentioned");
        IMPORTS_TO(other, old_root);
        SAVES_AT(start(other, NULL), old_root);
        CHECK(boxes == 0, "said again at the next start");
    } else if (!strcmp(name, "unplugged")) {
        char away[1400];
        OLD_SAVE(100);
        SAVES_AT(start(game, NULL), old_root);
        snprintf(away, sizeof away, "%s-away", old_root);
        snprintf(line, sizeof line, "\nsave_dir = %s", old_root);
        enter(other);
        if (p4_os_rename(old_root, away)) die("rename the kept folder");
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(old_root, "cannot be used"), "no window: the kept folder is missing");
        SAVES_AT(start(game, NULL), normal);
        CHECK(boxes == 0, "a missing folder is said at every start");
        NEW_SAVE(200); /* saved into the empty card */
        SAVES_AT(start(game, NULL), normal);
        CHECK(holds(ini, line), "the line was not kept");
        enter(other);
        if (p4_os_rename(away, old_root)) die("rename the kept folder back");
        SAVES_AT(start(other, NULL), old_root);
        CHECK(BOX_NAMES(old_root, normal), "the save made meanwhile is hidden without a word");
        enter(other);
        if (p4_os_rename(old_root, away)) die("rename the kept folder again");
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(old_root, "cannot be used"), "the second time the folder is missing goes unsaid");
        enter(other);
        if (p4_os_rename(away, old_root)) die("rename the kept folder back");
    } else if (!strcmp(name, "unplugged-both")) {
        char usb[1100], usb_save[1300];
        snprintf(usb, sizeof usb, "%s/usb", base);
        snprintf(usb_save, sizeof usb_save, "%s/mc0/BASLUS-21621Save2/BASLUS-21621Save2", usb);
        OLD_SAVE(10);
        NEW_SAVE(20);
        snprintf(line, sizeof line, "[game]\nsave_dir = %s\n", usb);
        put(ini, line);
        SAVES_AT(start(game, NULL), normal);
        snprintf(line, sizeof line, "\nsave_dir = %s", usb);
        CHECK(boxes == 2 && strstr(boxText, "cannot be used") != NULL && strstr(boxText, old_root) != NULL && holds(ini, line),
              "not both the missing folder and the old one said, or the line was overwritten");
        put(usb_save, "the drive's save");
        age(usb_save, 30);
        SAVES_AT(start(game, NULL), usb);
        CHECK(BOX_NAMES(usb, normal), "saves in the usual folder are not mentioned once the drive is back");
    } else if (!strcmp(name, "typo")) {
        snprintf(line, sizeof line, "[game]\nsave_dir = %s/svae\n", base);
        put(ini, line);
        OLD_SAVE(1);
        SAVES_AT(start(game, NULL), old_root); /* this start only */
        CHECK(BOX_NAMES("svae", "cannot be used") && holds(ini, "/svae"), "the line the player wrote was rewritten");
        NEW_SAVE(2);
        SAVES_AT(start(game, NULL), normal);
        CHECK(BOX_NAMES(normal, old_root), "not the old folder's saves alone");
        snprintf(line, sizeof line, "[game]\nsave_dir = %s/mc0/\n", normal);
        put(ini, line);
        SAVES_AT(start(game, NULL), normal);
        CHECK(strstr(boxText, "mc0/") != NULL && strstr(boxText, "cannot be used") != NULL, "a save_dir that is a card itself gives an empty card without a word");
    } else if (!strcmp(name, "moved")) {
        char moved[1100], there[1300] = "";
        snprintf(moved, sizeof moved, "%s/moved", base);
        OLD_SAVE(10);
        SAVES_AT(start(game, NULL), old_root);
        enter(other);
        if (p4_os_rename(game, moved)) die("move the game's folder");
        {
            char *now;
            root = start(moved, NULL);
            now = SDL_GetCurrentDirectory(); /* as the port names it */
            if (now == NULL) die("name the current folder");
            snprintf(there, sizeof there, "%sp4pc_save", now);
            SDL_free(now);
            SAVES_AT(root, there);
        }
        CHECK(BOX_NAMES(old_root, there), "the folder was changed without a window naming both");
        SAVES_AT(start(other, NULL), there);
        CHECK(boxes == 0 && holds(ini, "moved"), "the line was not brought up to date");
        enter(other);
        if (p4_os_rename(moved, game)) die("move the game's folder back");
    } else if (!strcmp(name, "two-versions")) {
        /* two copies of the game, each with its own p4pc_save: the remembered one is renamed, the other started */
        char v2[1300], v2_save[1500];
        {
            char *now;
            enter(other);
            now = SDL_GetCurrentDirectory();
            if (now == NULL) die("name the current folder");
            snprintf(v2, sizeof v2, "%sp4pc_save", now);
            SDL_free(now);
        }
        snprintf(v2_save, sizeof v2_save, "%s/mc0/BASLUS-21621Save2/BASLUS-21621Save2", v2);
        put(v2_save, "the second copy's save");
        age(v2_save, 10);
        OLD_SAVE(200);
        SAVES_AT(start(game, NULL), old_root);
        snprintf(line, sizeof line, "\nsave_dir = %s", old_root);
        {
            char away[1400];
            snprintf(away, sizeof away, "%s-away", old_root);
            enter(base);
            if (p4_os_rename(old_root, away)) die("rename the first copy's saves");
            unseen = 1;
            SAVES_AT(start(other, NULL), v2);
            CHECK(boxes == 0 && holds(ini, line), "an unseen change of folder was written down");
            unseen = 0;
            SAVES_AT(start(other, NULL), v2);
            CHECK(BOX_NAMES(old_root, v2), "the folder was changed without a window naming both");
            SAVES_AT(start(other, NULL), v2);
            CHECK(boxes == 0 && !holds(ini, line), "said again, or the line was not rewritten");
            enter(base);
            if (p4_os_rename(away, old_root)) die("rename the first copy's saves back");
        }
    } else if (!strcmp(name, "mods-notice")) {
        aemulusText = "these mods need PCSX2 code patches";
        unseen = 1;
        (void)start(game, NULL);
        CHECK(boxes == 0 && !holds(ini, "\nnotice = "), "a window nobody sees was opened, or counts as told");
        unseen = 0;
        (void)start(game, NULL);
        CHECK(BOX_NAMES("PCSX2", "patches") && holds(ini, "\nnotice = "), "the mods notice is not shown over the game's window");
        (void)start(game, NULL);
        CHECK(boxes == 0, "the mods notice came again");
    } else if (!strcmp(name, "stop-notice")) {
        p4cfg_clear();
        boxes = 0;
        gameWindow = NULL;
        p4cfg_notice_now("stop", "the game stops");
        CHECK(boxes == 1 && boxParent != NULL, "a stop before the game has a window: the box has no window of its own");
        gameWindow = SDL_CreateWindow("game", 64, 64, 0);
        p4cfg_show_notices(gameWindow);
        p4cfg_notice_now("stop", "the game stops");
        CHECK(boxes == 2 && boxParent == NULL, "a stop while playing: not said, or parented on another thread's window");
    } else if (!strcmp(name, "ownconfig")) {
        snprintf(line, sizeof line, "%s/my.ini", base);
        put(line, "[game]\n");
        set("P4PC_CONFIG", line);
        CHECK(start(game, NULL) == NULL, "a run with its own settings file has a save folder of its own");
        {
            char card[2048] = "", want[2048];
            snprintf(want, sizeof want, "%s/mc0", old_root);
            CHECK(p4save_default_card(card, sizeof card) == 0 && (same(card, want) || same(card, "p4pc_save/mc0")), "--import-save does not write where that game reads (./p4pc_save)");
        }
    } else {
        printf("savedir_test: unknown scenario %s\n", name);
        return 2;
    }
    if (seededOld) CHECK(holds(old_save, "the old place's save"), "the old save changed or is gone");
    if (seededNew) CHECK(holds(new_save, "the usual place's save"), "the usual place's save changed or is gone");
    printf("savedir_test %s: %s\n", name, failures ? "FAILED" : "ok");
    return failures != 0;
}
