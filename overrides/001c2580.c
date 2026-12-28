/* K_Cmd_ADVANCE_DUNGEON_FLOOR (retail 0x001C2580), "go up the stairs". With the extra "Highest floor" on (include/p4pc/qol.h, docs/EXTRAS.md) the stairs of the Tartarus
 * entrance first open the game's own Terminal list with two rows: 2F and the highest floor reached. 2F is the retail step; the highest floor is the floor the game itself keeps in
 * integer slot 8 (VILLAGE.BF reads the same slot for the Terminal's tower), capped at 262F, the Terminal's own last row; Circle stays at the entrance.
 * Off, or anywhere else, or when nothing higher than 2F has been reached: the retail two calls.
 *
 * The list is the Terminal's screen (config/mirror_fixes.txt puts the two rows in and reads the choice back through the three variables below). */
#include "p4pc/qol.h"
#include "Kosaka/k_sequence.h"
#include "datCalendar.h"
#include "g_flags.h"

extern int p4qol_script_is(const char* name);
extern KwlnTask* gStratumPartsTask;

/* Main/admini.h's two names, not the header: it brings a struct this unit never uses, which the 64-bit build's layout check counts. */
#define P4QOL_ADMINI_SEQ_DUNGEON 5
extern void adminiChangeSeq(s8 seqId, void* seqData, u32 seqDataSize, u8 isNotRestorable);

/* While it is set, coming back to the entrance sends knocked-out and tired friends home: its script (F032 f032_002_init) checks them and clears it. The game sets it when the party
 * climbs to 2F and to the floor after each access point (DUNGEONAT.BF party_tiredness); the jump to the highest floor passes over those, so it sets it itself. */
#define P4QOL_FLG_ENTRANCE_CHECK 3108

/* 1 while the Terminal's screen is the stairs' question */
int p4qolStairsMenu;
/* the highest floor of the list's second row, and the floor the player chose (0: he stayed) */
int p4qolStairsHighest;
int p4qolStairsPick;

// FUN_001c2580
u32 K_Cmd_ADVANCE_DUNGEON_FLOOR()
{
    static int sWaitsForFade;

    if (scrGetCmdTimer() == 0)
    {
        s32 highest = datGetAuxData(8);

        sWaitsForFade = 0;
        p4qolStairsMenu = 0;
        if (highest > 262)
        {
            highest = 262;
        }
        if (highest > 2 && p4qol_on(P4QOL_HIGHEST_FLOOR) && p4qol_script_is("start_exploration") && K_FldDungeon_GetCurrentFloor() == 1)
        {
            p4qolStairsHighest = highest;
            p4qolStairsPick = 0;
            p4qolStairsMenu = 1;
            gStratumPartsTask = Y_StParts_CreateStratumPartsProcTask(0, 1, 0);
            return false;
        }
    }
    else
    {
        if (sWaitsForFade)
        {
            SeqDungeon data;

            if (H_Fade_IsIdleOrHolding() == false)
            {
                return false;
            }
            /* what the Terminal's own rows do (VILLAGE.BF) */
            datSetFlag(FLG_KEEP_SMAP_MARKED_CELLS, false);
            datSetFlag(P4QOL_FLG_ENTRANCE_CHECK, true);
            H_Snd_PlaySeCue(HSND_BANK_SPU_BSE, 8, 3, 5);
            clndStopActionTask();
            data.floor = (u32)p4qolStairsHighest;
            data.entryId = 0;
            adminiChangeSeq(P4QOL_ADMINI_SEQ_DUNGEON, &data, sizeof(data), false);
            K_FldUnit_SuspendThinkTasks();
            return true;
        }
        if (p4qolStairsMenu)
        {
            if (gStratumPartsTask != NULL)
            {
                return false;
            }
            Y_StParts_FreeStratumCfg();
            p4qolStairsMenu = 0;
            if (p4qolStairsPick > 2)
            {
                H_Fade_FadeOut();
                H_Fade_SetType(6);
                H_Fade_SetDuration(10);
                sWaitsForFade = 1;
                return false;
            }
            if (p4qolStairsPick != 2)
            {
                /* Circle, he stayed: the script had stopped the entrance's music for the climb */
                K_FldFrame_StartFieldBgm();
                return true;
            }
        }
    }

    K_FldUnit_SuspendThinkTasks();
    K_FldDungeon_BeginNextFloor();

    return true;
}
