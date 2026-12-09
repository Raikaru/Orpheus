/* State-keyed scripted input (P4PC_INPUT_SCRIPT, src/platform/pad/input_script.c, docs/p3/INPUT-SCRIPTS.md).
 *
 * P4PC_AUTOPRESS presses buttons at flip numbers; when control returns to the player depends on host speed and thread phase, so
 * a timed press is swallowed or lands on the wrong screen. An input script presses when the *game's own memory* says the game
 * can take the press: the field scene, the hero's control, a message window, a started procedure, the Town Map cursor, the battle
 * command wheel, a flag. */
#ifndef P4PC_INPUT_SCRIPT_H
#define P4PC_INPUT_SCRIPT_H

#include <stdint.h>

/* 1 when P4PC_INPUT_SCRIPT or P4PC_INPUT_STATE_LOG is set (checked once). */
int p4pc_input_script_active(void);
/* The buttons (P4PC_PAD_* mask) the script holds down on this flip; the state is read here, once per flip, on the game thread (the pad poll). */
uint16_t p4pc_input_script_buttons(uint32_t flip);
/* A line the game printed (printf of the decomp: "procedure start <name>", dialogue and choice prints): `wait log=...` and `wait proc=...` see it. Any thread. */
void p4pc_input_script_log_line(const char *line);
/* The player-character collision controller update (p3_addr.c, p4pc_hero_log): records the hero's position and carries out `teleport`. */
void p4pc_input_script_hero(unsigned id, float *pos);

#endif
