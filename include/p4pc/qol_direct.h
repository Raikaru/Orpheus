/* The extra "Direct commands" (include/p4pc/qol.h, docs/EXTRAS.md): a friend whose tactic is Direct Commands gets the hero's own command wheel in his turn.
 *
 * The game's tactic numbers (DatUnit::aiTactic) are part of a save, so ours never goes there: a friend on Direct Commands has the game's Act Freely in his record and a mark
 * here. The mark counts only while the game's own number is Act Freely. The marks last as long as the game's tactics do (its Tactics memory option) and are kept in the
 * [extras] section of the settings file.
 *
 * Called from the battle code through rows of config/mirror_fixes.txt. Numbers only, game thread only. */
#ifndef P4PC_QOL_DIRECT_H
#define P4PC_QOL_DIRECT_H

#ifdef __cplusplus
extern "C" {
#endif

/* The row of the Tactics list, one after the game's last tactic (AI_TACTIC_ORGIA_MODE 10). Never stored in a unit. */
#define P4DIRECT_TACTIC 11

/* A fight begins / ends: the marks are read / kept or dropped, as the game does with its tactics. */
void p4direct_fight_start(void);
void p4direct_fight_end(void);

/* btlOrderUpdate: 1 when the party member `pcId`, whose tactic in the game is `tactic`, gets the wheel in the turn that starts now. */
int p4direct_turn(int pcId, int tactic);

/* The Tactics menu. offered: the list has our row. shown: the number the menu shows for a member. chosen: the menu gives `pcId` the tactic `tactic`; the answer is the number
 * for his record. */
int p4direct_offered(void);
int p4direct_shown(int pcId, int tactic);
int p4direct_chosen(int pcId, int tactic);

/* The wheel opens for the party member `pcId`; from then on `wheel_pc` is him (1 the hero, always so with the extra off). */
void p4direct_wheel_open(int pcId);
int p4direct_wheel_pc(void);
/* Whom the enemies face: the friend whose wheel opened last, until the next turn begins; otherwise the hero, as always. */
void p4direct_turn_begins(void);
int p4direct_focus_pc(void);
/* A boss fight's own view (eye and the point it looks at, x y z) made for the hero, turned round the bosses until it stands behind `member` as it stood behind the hero. */
void p4direct_boss_view(const float *hero, const float *member, const float *boss, float *eye, float *at);
/* Item in a friend's wheel is the hero's bag. chosen: the wheel's user takes `itemId`. item_pc: who pays for the item `pcId` uses now: the hero when it was chosen at the wheel in
 * this turn, else `pcId` (the game's tactics use a friend's own 12 item slots; an item that is in none of them would be counted down behind the last slot, btlEfficacy.c 0x002D8110). */
void p4direct_item_chosen(int itemId);
int p4direct_item_pc(int pcId, int itemId);
/* The entry the wheel and its lists open on (datAuxData.h 0x30..0x34): the hero's is the game's own; a friend has his own, forgotten when the game ends. */
int p4direct_wheel_memory(int aux);
void p4direct_wheel_remember(int aux, int value);

/* The navigator's lesson about the analysis (bp_tut.c): its help window has closed. The next one to show (a BmdHeader), or NULL: none, or it was shown already. */
void *p4direct_tutorial_window(void);

#ifdef __cplusplus
}
#endif

#endif
