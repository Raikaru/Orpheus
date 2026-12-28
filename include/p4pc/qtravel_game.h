/* Quick travel's two hooks into the field (include/p4pc/qtravel_game.inc, pasted into the field's event unit by config/mirror_fixes.txt). */
#ifndef P4PC_QTRAVEL_GAME_H
#define P4PC_QTRAVEL_GAME_H

/* After a field has placed the party at its arrival point: a trip to a shop's door puts them in front of it instead. Nothing otherwise. */
void p4qtravel_arrive(u16 majorId, u16 minorId);

#endif
