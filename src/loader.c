/* Entry point for p3pc. Loads the retail SLUS_216.21 image (src/image.c), patches it, and enters the game through p4pc_start
 * (src/crt.c). Izanagi's loader also started Golden mode, the mod host and the battle simulator; none of those
 * exist here. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "p4pc/build_id.h"
#include "p4pc/crt.h"
#include "p4pc/game_profile.h"
#include "p4pc/image.h"
#include "p4pc/os.h"
#include "p4pc/save_import.h"
#include "platform/diag/p4diag.h"
#include "platform/diag/p4latency.h"

#if defined(_WIN32) || (defined(__linux__) && !defined(__ANDROID__))
#include "platform/config/p4iso.h"
#define P4PC_PLAYER_DISC 1
#endif

static int usage(const char *argv0)
{
    static const char *const rows[][2] = {
        {"", "play; the first run asks for your disc image"},
        {"<" P4_GAME_ELF ">", "start from an extracted game executable instead"},
        {"--import-save FILE_OR_FOLDER [--slot N]", "copy a PS2 save into the game's memory card"},
        {"--help", "this text"},
    };
    const char *program = argv0 != NULL && *argv0 ? argv0 : "p3pc";

    for (const char *p = program; *p; p++) {
        if (*p == '/' || *p == '\\') program = p + 1;
    }
    fprintf(stdout, "%s: %s (%s) on PC, played from your own disc image.\n\nusage:\n", "Orpheus", P4_GAME_TITLE, P4_GAME_REGION);
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; i++) {
        fprintf(stdout, "  %s %-40s %s\n", program, rows[i][0], rows[i][1]);
    }
    fprintf(stdout, "\nThe disc image is `iso` under [game] in p4pc.ini (or the P4PC_ISO environment variable).\n");
    return 0;
}

/* argv[1] is a help spelling. A byte loop: the game's own strcmp is the retail one, not for port startup. */
static int is_help(const char *arg)
{
    static const char *const spellings[] = {"--help", "-h", "/?"};

    for (size_t i = 0; i < sizeof spellings / sizeof spellings[0]; i++) {
        const char *a = arg, *b = spellings[i];
        while (*a != '\0' && *a == *b) {
            a++;
            b++;
        }
        if (*a == *b) return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && is_help(argv[1])) return usage(argv[0]);
    if (p4_os_restart_init(argc, argv) != 0) return 1;
    p4_os_crash_build_set(p4_build_id()); /* the native crash report names the build */
    int import_status = p4save_import_cli(argc, argv);
    if (import_status >= 0) return import_status;
    const char *path = argc > 1 ? argv[1] : P4_GAME_ELF;
#ifdef P4PC_PLAYER_DISC
    /* Started with no arguments, as a player does: the disc is the player's own (asked for once), and the executable is read from it. */
    char elf[1100];

    if (argc <= 1) {
        p4iso_player_log();
        fprintf(stderr, "p3pc: build %s\n", p4_build_id()); /* first line of the log */
        if (p4iso_prepare(elf, sizeof elf) != 0) {
            return 1;
        }
        path = elf;
    }
#endif
    p4lat_install(); /* P4PC_LATENCY_TRACE: the pad-to-blank latency trace (before the first frame) */
    p4diag_startup(path); /* the log's header: build, system, settings, the disc check (player runs only) */
    p4pc_trap_configure();

    uint32_t entry = p4pc_load_image(path);
    size_t patched = p4pc_apply_patches();
    fprintf(stderr, "p3pc: patched %zu function pointers\n", patched);
    fprintf(stderr, "p3pc: entering game (PS2 entry 0x%08x)\n", (unsigned)entry);

    p4save_import_settings_init();
    char *game_argv[] = { (char *)path, NULL };
    p4pc_start(1, game_argv);
    return 0;
}
