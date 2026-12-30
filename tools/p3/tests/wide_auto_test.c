/* wide_auto_test.c : the game has two layouts, 16:9 and 4:3. video.aspect = auto (by the window's shape) and a hand-written N:M (by its own ratio) take the
 * one that leaves less of that shape in bars, keep it, and the log says which. p3_widescreen.c is the tree's; updateAspect and firstShape are cut out of the
 * renderer by wide_auto_test.py (cut.inc). One case per process (the layout is latched): argv[1] = the case's number; without one: how many there are. The
 * first line a case prints is what its log has to say (16:9, 4:3, or - for no line). */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

#include "p4pc/p3_widescreen.h"
#include "p4cfg.h"

static P4CfgVideo video;
const P4CfgVideo *p4cfg_video(void) { return &video; }
int p4mods_replaces_data(const char *key) { (void)key; return 0; }

/* what updateAspect asks of SDL and of the renderer */
typedef struct SDL_Window SDL_Window;
typedef unsigned SDL_DisplayID;
typedef struct { int w, h; } SDL_DisplayMode;
static int sWinW, sWinH;
static SDL_DisplayMode sScreen;
static int SDL_GetWindowSizeInPixels(SDL_Window *window, int *w, int *h) { (void)window; *w = sWinW, *h = sWinH; return 1; }
static SDL_DisplayID SDL_GetDisplayForWindow(SDL_Window *window) { (void)window; return 1u; }
static const SDL_DisplayMode *SDL_GetCurrentDisplayMode(SDL_DisplayID display) { (void)display; return &sScreen; }
static float sWide;   /* the picture's width over 4:3 */
static void p4gl_aspect_set(float wide) { sWide = wide; }
static int sAspectMode;
static float sAspectRatio;   /* a tree without the repair reads it */

#include "cut.inc"

static int bad;
static void near(const char *what, float got, float want)
{
    if (got < want - 0.001f || got > want + 0.001f) { printf("FAIL %s: %.4f, want %.4f\n", what, got, want); bad = 1; }
}

#define AUTO P4CFG_ASPECT_AUTO
#define NM P4CFG_ASPECT_FIXED
#define WIDE (4.0f / 3.0f) /* the 16:9 layout, over 4:3 */

int main(int argc, char **argv)
{
    /* the window at the first measure, then another while playing */
    static const struct {
        const char *what;
        int mode;
        float ratio;
        int w, h, full, screenW, screenH, laterW, laterH;
        float want;
    } kCases[] = {
        {"auto: 21:9 takes the 16:9 layout", AUTO, 0, 2520, 1080, 0, 0, 0, 1920, 1080, WIDE},
        {"auto: 32:9 takes the 16:9 layout", AUTO, 0, 3840, 1080, 0, 0, 0, 1280, 960, WIDE},
        {"auto: 16:10 (Steam Deck) takes the 16:9 layout", AUTO, 0, 1280, 800, 0, 0, 0, 2520, 1080, WIDE},
        {"auto: 16:9", AUTO, 0, 1920, 1080, 0, 0, 0, 1280, 800, WIDE},
        {"auto: 3:2 takes 4:3, which loses less", AUTO, 0, 1920, 1280, 0, 0, 0, 1920, 1080, 1.0f},
        {"auto: 5:4 takes 4:3", AUTO, 0, 1280, 1024, 0, 0, 0, 2520, 1080, 1.0f},
        {"auto: 4:3", AUTO, 0, 640, 480, 0, 0, 0, 1280, 720, 1.0f},
        {"auto, fullscreen: the screen decides, not the window that is not there yet", AUTO, 0, 640, 448, 1, 2520, 1080, 2520, 1080, WIDE},
        {"written 21:9", NM, 21.0f / 9.0f, 1920, 1080, 0, 0, 0, 2520, 1080, WIDE},
        {"written 32:9", NM, 32.0f / 9.0f, 3840, 1080, 0, 0, 0, 1280, 960, WIDE},
        {"written 16:10", NM, 1.6f, 1280, 800, 0, 0, 0, 640, 480, WIDE},
        {"written 1.78:1", NM, 1.78f, 1920, 1080, 0, 0, 0, 640, 480, WIDE},
        {"written 3:2", NM, 1.5f, 1920, 1280, 0, 0, 0, 2520, 1080, 1.0f},
        {"written 5:4", NM, 1.25f, 2520, 1080, 0, 0, 0, 1280, 1024, 1.0f},
        {"16:9 as written", P4CFG_ASPECT_16_9, 0, 2520, 1080, 0, 0, 0, 1280, 960, WIDE},
        {"4:3 as written", P4CFG_ASPECT_4_3, 0, 2520, 1080, 0, 0, 0, 1280, 800, 1.0f},
    };
    const int cases = (int)(sizeof kCases / sizeof kCases[0]);

    if (argc < 2) return printf("%d\n", cases), 0;
    {
        const int i = atoi(argv[1]);
        const int said = kCases[i].mode == AUTO || kCases[i].mode == NM;

        printf("%s\n", !said ? "-" : kCases[i].want > 1.1f ? "16:9" : "4:3");
        video.aspect = sAspectMode = kCases[i].mode;
        video.aspectRatio = sAspectRatio = kCases[i].ratio;
        video.fullscreen = kCases[i].full;
        sWinW = kCases[i].w, sWinH = kCases[i].h, sScreen.w = kCases[i].screenW, sScreen.h = kCases[i].screenH;
        updateAspect(NULL);
        near(kCases[i].what, sWide, kCases[i].want);
        if (p3ws_active() != (kCases[i].want > 1.1f)) { printf("FAIL %s: the game's layout\n", kCases[i].what); bad = 1; }
        sWinW = kCases[i].laterW, sWinH = kCases[i].laterH;
        updateAspect(NULL);
        near("the window changed its shape: only the bars change", sWide, kCases[i].want);
    }
    return bad;
}
