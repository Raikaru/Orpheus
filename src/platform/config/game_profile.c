/* The game profile (include/p4pc/game_profile.h) as a runtime table, for diagnostics and the disc check. */
#include "p4pc/game_profile.h"

static const P4GameProfile profile = {
    P4_GAME_ID, P4_GAME_TITLE, P4_GAME_SHORT_TITLE, P4_GAME_REGION, P4_GAME_SERIAL, P4_GAME_ELF, P4_GAME_ELF_SHA1,
    P4_GAME_SAVE_PREFIX, P4_GAME_SAVE_PREFIX_G,
    P4_GAME_CVM_COUNT, P4_GAME_CVM_LABELS, P4_GAME_CVM_FILES,
    P4_GAME_GP, P4_GAME_IMAGE_LO, P4_GAME_IMAGE_HI, P4_GAME_BSS_LO, P4_GAME_BSS_HI,
};

const P4GameProfile *p4_game_profile(void)
{
    return &profile;
}
