/* The update check under RecompLauncher (src/platform/diag/p4update.c): with RECOMPLAUNCHER=1 no request of any kind starts, whatever the settings file says: not at
 * start (p4update_init), not by "check now", not by switching the Config toggle on (p4update_set_enabled + p4update_check_now, what the SUPPORT page's toggle does).
 * Without it (unset, "0", "") a check with the setting on still runs and "check now" still works. A fake transport counts the requests; nothing connects.
 * Prints "p4update_managed_test: ok (N checks)" and exits 0, or the failing lines and exits 1. Run on a build host: tools/p3/tests/p4update_managed.sh. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <process.h>
#define getpid _getpid
#else
#include <unistd.h>
#endif

#include <SDL3/SDL.h>

#include "../../../src/platform/config/p4cfg.h"
#include "../../../src/platform/diag/p4update.h"
#include "p4pc/hostpath.h"
#include "p4pc/os.h"

static int checks, failures;

#define CHECK(c)                                                         \
    do {                                                                 \
        checks++;                                                        \
        if (!(c)) {                                                      \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); \
            failures++;                                                  \
        }                                                                \
    } while (0)

static const char kRelease[] = "{\"tag_name\":\"v0.2.0\",\"draft\":false,\"prerelease\":false}";

static int fetch_calls;
static int64_t fake_now = 2000000000;

static int fake_fetch(const char *url, char *body, size_t cap, size_t *len)
{
    (void)url;
    fetch_calls++;
    snprintf(body, cap, "%s", kRelease);
    *len = strlen(body);
    return 0;
}

static int64_t clock_now(void)
{
    return fake_now;
}

static char root[300];

static void settings(const char *text)
{
    char path[600];
    FILE *f;

    snprintf(path, sizeof path, "%s/orpheus.ini", root);
    f = p4_host_fopen(path, "wb");
    CHECK(f != NULL);
    if (f != NULL) {
        fputs(text, f);
        fclose(f);
    }
    p4_os_setenv("P4PC_CONFIG", path, 1);
    p4cfg_clear();
    p4cfg_load();
}

/* a profile folder of its own per case: no cache from an earlier one, so a request is due */
static void fresh_dir(const char *name, char *out, size_t cap)
{
    snprintf(out, cap, "%s/%s", root, name);
    p4_host_mkdir(out);
}

int main(void)
{
    char dir[600];
    P4UpdateInfo info;

    snprintf(root, sizeof root, "p4um_test_%d", (int)getpid());
    p4_host_mkdir(root);
    p4_os_setenv("P4PC_UPDATE_CHECK", "", 1);
    p4update_set_fetch(fake_fetch);
    p4update_set_clock(clock_now);
    settings("[updates]\ncheck = 1\n");

    /* RecompLauncher not involved: the check runs, "check now" works, the toggle's pair of calls starts one */
    p4_os_setenv("RECOMPLAUNCHER", "", 1);
    CHECK(p4update_managed() == 0 && p4update_enabled() == 1);
    fresh_dir("plain", dir, sizeof dir);
    fetch_calls = 0;
    p4update_init(dir, "v0.1.5");
    CHECK(p4update_wait(5000) == 1 && fetch_calls == 1);
    p4update_get(&info);
    CHECK(info.enabled && info.state == P4UPDATE_AVAILABLE);
    CHECK(p4update_check_now() == 0 && p4update_wait(5000) == 1 && fetch_calls == 2);
    p4_os_setenv("RECOMPLAUNCHER", "0", 1); /* only "1" is the launcher */
    CHECK(p4update_managed() == 0 && p4update_enabled() == 1);

    /* under RecompLauncher: nothing starts, whatever the file says */
    p4_os_setenv("RECOMPLAUNCHER", "1", 1);
    CHECK(p4update_managed() == 1 && p4update_enabled() == 0);
    fresh_dir("launcher", dir, sizeof dir);
    fetch_calls = 0;
    p4update_init(dir, "v0.1.5");
    CHECK(p4update_wait(1000) == 1 && fetch_calls == 0);
    p4update_get(&info);
    CHECK(!info.enabled && info.state == P4UPDATE_UNKNOWN && !info.checking);
    CHECK(p4update_check_now() == -1);
    CHECK(p4update_wait(1000) == 1 && fetch_calls == 0);
    /* the SUPPORT toggle: it writes the setting, then asks at once */
    settings("[updates]\ncheck = 0\n");
    CHECK(p4update_set_enabled(1) == 0);
    CHECK(p4update_check_now() == -1);
    CHECK(p4update_wait(1000) == 1 && fetch_calls == 0);
    p4update_get(&info);
    CHECK(!info.enabled && info.state == P4UPDATE_UNKNOWN);

    /* and back to a plain run: the same file, the same folder, now it asks */
    p4_os_setenv("RECOMPLAUNCHER", "", 1);
    CHECK(p4update_managed() == 0 && p4update_enabled() == 1);
    CHECK(p4update_check_now() == 0 && p4update_wait(5000) == 1 && fetch_calls == 1);

    if (failures != 0) {
        fprintf(stderr, "p4update_managed_test: %d of %d checks failed\n", failures, checks);
        return 1;
    }
    printf("p4update_managed_test: ok (%d checks)\n", checks);
    return 0;
}
