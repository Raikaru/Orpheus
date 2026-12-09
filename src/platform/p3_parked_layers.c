/* The Persona 4 product layers Orpheus does not build (Izanagi's: Golden mode, the mod host's game tables, the battle simulator, the
 * settings pages, lockstep and the test harnesses) leave a few calls in the platform code they were hooked into (the renderer, the
 * movie player, the pad). This file answers them as an inactive layer would: nothing is on, nothing is drawn, no table is loaded.
 * Each definition keeps the prototype of its header, so a signature drift is a compile error. When a layer is brought back for
 * Persona 3 its own object replaces the matching stubs here. */
#include <SDL3/SDL.h>
#include <stddef.h>
#include <stdint.h>

#include "p4pc/battle_live.h"
#include "p4pc/battle_sim.h"
#include "p4pc/game_mode.h"
#include "p4pc/game_passive_grant.h"
#include "p4pc/game_skills_native.h"
#include "p4pc/golden_debug.h"
#include "p4pc/golden_debug_entry.h"
#include "p4pc/golden_movie.h"
#include "p4pc/lockstep.h"
#include "p4pc/lockstep_disc.h"
#include "p4pc/settings.h"
#include "p4pc/settings_native.h"

/* the one mode there is: the retail PS2 game */
P4GameMode p4_game_mode(void) { return P4_GAME_MODE_PS2; }

/* battle simulator and live-battle hooks: off */
int p4_battle_sim_renderless;
int p4_battle_live_active;
void p4_battle_live_before_present(void) {}
int p4_battle_sim_graphics_open(void) { return 0; }

/* the P4 test harnesses and drivers, called once per presented frame */
void p4pc_battle_harness_frame(unsigned frame) { (void)frame; }
void p4pc_menu_harness_frame(unsigned frame) { (void)frame; }
void p4pc_newgame_gate_frame(unsigned frame) { (void)frame; }
void p4pc_title_driver_frame(unsigned frame) { (void)frame; }
void p4pc_battle_driver_frame(unsigned frame) { (void)frame; }

/* lockstep (retail-reference comparison): not running */
int p4pc_lockstep_draw_active(void) { return 0; }
void p4pc_lockstep_drawline(const char *line) { (void)line; }
void p4pc_lockstep_frame(void (*capture)(const char *)) { (void)capture; }
void p4pc_lockstep_presented(void) {}
void p4pc_lockstep_disc_poll(const void *handle) { (void)handle; }

/* the settings pages and their pad/event hooks: nothing registered, nothing active */
void p4_settings_message(const char *message) { (void)message; }
int p4_settings_register(const P4SettingsEntry *entry) { (void)entry; return -1; }
int p4_settings_active(void) { return 0; }
void p4_settings_pad(SDL_Gamepad *gamepad) { (void)gamepad; }
int p4_settings_event(const SDL_Event *event) { (void)event; return 0; }
void p4_settings_native_frame_end(void) {}
int p4_settings_model_capturing(void) { return 0; }

/* mod-host game tables: no skill or passive overrides */
int p4_game_skill_active(uint32_t id) { (void)id; return 0; }
int p4_game_passive_enemy_has(uint32_t enemy, uint32_t skill) { (void)enemy; (void)skill; return 0; }

/* Golden mode (P4G data on the PS2 engine): the debug-entry policy and the USM movie reader */
const P4GoldenDebugPolicy *p4_golden_debug_policy(void) { return NULL; }
int p4_golden_debug_omit_fixup(const P4GoldenDebugPolicy *policy, uint32_t address, uint32_t size, char *reason, size_t capacity)
{ (void)policy; (void)address; (void)size; (void)reason; (void)capacity; return 0; }
void p4_golden_debug_require_entry(uint32_t pc, uint32_t table, uint32_t selector) { (void)pc; (void)table; (void)selector; }
int p4_golden_movie_open(P4GoldenMovie **out, P4UsmRead read, void *context, uint64_t size, unsigned channel, uint64_t user_key)
{ (void)out; (void)read; (void)context; (void)size; (void)channel; (void)user_key; return -1; }
const P4UsmInfo *p4_golden_movie_info(const P4GoldenMovie *movie) { (void)movie; return NULL; }
int p4_golden_movie_next(P4GoldenMovie *movie, struct P4Mpeg2Frame *frame) { (void)movie; (void)frame; return -1; }
int p4_golden_movie_audio(P4GoldenMovie *movie, int16_t *pcm, uint32_t frames) { (void)movie; (void)pcm; (void)frames; return 0; }
int p4_golden_movie_rgba(struct SwsContext **context, const struct P4Mpeg2Frame *frame, uint8_t *rgba, int width, int height)
{ (void)context; (void)frame; (void)rgba; (void)width; (void)height; return -1; }
void p4_golden_movie_close(P4GoldenMovie *movie) { (void)movie; }
