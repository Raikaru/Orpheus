/* Whether the game lays out for 16:9 (include/p4pc/p3_widescreen.h, docs/p3/WIDESCREEN.md). The decision is made once and kept: the aspect setting needs a restart
 * (the game builds its camera, and the rows of config/widescreen_sites.tsv place their layers, for one shape of frame). */
#include <math.h>

#include "p4pc/p3_widescreen.h"
#include "p4cfg.h"

static int sState; /* 0 undecided, 1 on, -1 off */

int p3ws_active(void)
{
    if (sState == 0) {
        const P4CfgVideo *video = p4cfg_video();

        if (video->aspect == P4CFG_ASPECT_16_9) {
            sState = 1;
        } else if (video->aspect == P4CFG_ASPECT_4_3) {
            sState = -1;
        } else {
            return 0; /* auto: the window has not been measured yet */
        }
    }
    return sState > 0;
}

void p3ws_decide_auto(int width, int height)
{
    if (sState != 0 || width <= 0 || height <= 0) {
        return;
    }
    {
        const float aspect = (float)width / (float)height;
        const float wide = 16.0f / 9.0f;

        sState = fabsf(aspect - wide) <= 0.02f * wide ? 1 : -1;
    }
}

float p3ws_scene_fov(float fov)
{
    return p3ws_active() && p4cfg_video()->cutsceneFov ? fov / 1.2578125f : fov;
}
