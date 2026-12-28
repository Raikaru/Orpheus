/* What pad_sdl.c and ps2_pad.c name outside themselves and the rumble test has no use for. */
#include <stdint.h>

#include "p4pc/input_script.h"
#include "p4pc/p3_addr.h"
#include "p4pc/settings.h"

int p4_battle_sim_renderless;
uint8_t *p4_guest_base; /* the test gives it a block: ps2_pad.c reads the game's frame count there */

uint32_t p3_no_counterpart_soft(uint32_t p4_addr, const char *site)
{
    (void)site;
    return p4_addr;
}

void p4_settings_service(void) {}
int p4pc_input_script_active(void) { return 0; }
uint16_t p4pc_input_script_buttons(uint32_t flip)
{
    (void)flip;
    return 0;
}
