/* The 60 Hz update mode (EXPERIMENTAL, docs/p3/FRAMERATE.md).
 *
 * Persona 3 counts everything in updates: one kwlnUpdate is one flip, 30 a second. With P4PC_FRAMERATE=60 the update loop runs twice as often for the parts of the game
 * that are converted, and the rest of the game keeps its 30 Hz tick. An update is a TICK update (everything the game does per update runs, as it does at 30) or a SUB-TICK
 * update (only the tasks of the roster in src/platform/dt.c run, the pad is the live one without new edges, nothing discrete advances). They alternate, tick first.
 *
 *   p4_dt        how much continuous state an update advances, in ticks: exactly 1.0f whenever the mode is off, 0.5f in the mode. A converted site writes
 *                `x = x + v * p4_dt;` (two statements): at 1.0f the product is v bit for bit, so the game at 30 does not change.
 *   p4_dt_ticks  1 on a tick update and whenever the mode is off, 0 on a sub-tick update. Counters, waits, one-shot work and every random draw run only when it is 1.
 *   p4_dt_active 1 on both updates of a pair while the mode is on.
 *
 * All three are read-only for the game; src/platform/dt.c sets them once per update, at the start of kwlnUpdate. */
#ifndef P4PC_DT_H
#define P4PC_DT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

extern float p4_dt;
extern int32_t p4_dt_ticks;
extern int32_t p4_dt_active;

/* 30 (the default: the game's own update) or 60 (P4PC_FRAMERATE / video.framerate; any higher rate is limited to 60). */
uint32_t p4dt_rate(void);
/* Start of kwlnUpdate: decides what this update is and publishes the three variables. A tick update turns the mode on only while every task alive is known (the roster). */
void p4dt_begin_update(void);
/* Called by the flips: closes the work measurement of the update (P4PC_DT_LOG). */
void p4dt_work_note(void);
/* 1 on a sub-tick update. */
int p4dt_sub_update(void);
/* kwlnTaskUpdate, before a task runs: whether it runs in this update, and sets p4_dt for it (0.5 for a roster task of the mode, else 1.0). */
int p4dt_task_begin(const char *name);
/* A sub-tick update's pad: the live sticks and held buttons, no edges, put into the copy of the pad record a task is handed (gPads), after kwlnTaskUpdate copied gWorkPads. */
void p4dt_pad_overlay(void);
/* The clock of the scripted and injected input (kernel_init.c): the flip counter, which in a sub-tick update still names the tick the pair began with (the flip counter
 * counts ticks and has moved on at the end of the tick update), so the input a script gives is decided once, at the tick, from the game's state as it is at 30 Hz. */
uint32_t p4dt_input_clock(void);
/* Game ticks so far (ticks updates, mode on or off). */
uint64_t p4dt_game_ticks(void);

#ifdef __cplusplus
}
#endif

#endif
