#!/usr/bin/env python3
"""qol_hooks_test.py SRC OUT [CC]: the extras' own code in the game (the rows of config/mirror_fixes.txt tagged "[extras KEY]", overrides/001c2580.c and Quick travel's button), compiled as it stands with stand-ins for the
game's calls and run: with a switch off each piece does what the line it replaced does, with it on what docs/EXTRAS.md says. No disc.

SRC is the source tree, OUT a folder for the generated C. Exit 0 = all checks pass."""
import os
import re
import subprocess
import sys

src, out = sys.argv[1], sys.argv[2]
cc = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("CC", "cc")
os.makedirs(out, exist_ok=True)


def rows(key, unit):
    found = []
    for line in open(os.path.join(src, "config/mirror_fixes.txt"), encoding="utf-8", errors="surrogateescape"):
        f = line.rstrip("\n").split("\t")
        if len(f) >= 4 and f[0] == unit and f[3].startswith("[extras %s]" % key):
            found.append((f[1].replace("\\n", "\n"), f[2].replace("\\n", "\n")))
    return found


def pick(key, unit, mark):
    """the one row of `key` in `unit` whose replaced text contains `mark`: (old, new)"""
    hit = [r for r in rows(key, unit) if mark in r[0]]
    assert len(hit) == 1, "%s %s %r: %d rows" % (key, unit, mark, len(hit))
    return hit[0]


drain = pick("never_tired", "src/Battle/btlMain.c", "datAddFatigueCounter(pcId, -1);")
zero = pick("never_tired", "src/Battle/btlMain.c", "datGetFatigueCounter(memberId) == 0")
floor = pick("never_tired", "src/Main/Battle/Data/datUnit.c", "datAddFatigueCounter(pcId, -1);")
script = pick("never_tired", "src/Kosaka/k_command.c", "datSetPhysicalCondition(")
night = pick("night_shops", "src/Kosaka/k_command.c", "datGetTime()")
whois = pick("night_shops", "src/Script/scrTraceCode.c", "scrGetCmdTimer")
exp = pick("shared_exp", "src/Main/Battle/Result/br_root.c", "FLG_NAVI_FUUKA")
share = exp[1][exp[1].index("    /* shared EXP"):exp[1].index("    if (datGetFlag(FLG_NAVI_FUUKA)")]
helper = whois[1][:whois[1].index("u32 scrGetCmdTimer")]
stairs = re.sub(r'(?m)^#include .*$', "", open(os.path.join(src, "overrides/001c2580.c"), encoding="utf-8").read())
_list = pick("highest_floor", "src/Yajima/y_stparts.c", "void* Y_StParts_UpdateStratumPartsProcTask")[1]
listrows = _list[_list.index("static void p4qolStairsRows"):_list.index("void* Y_StParts_UpdateStratumPartsProcTask")]

PRELUDE = r'''
#include <stdio.h>
#include <string.h>
#include <stddef.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed char s8; typedef short s16; typedef int s32;
#define false 0
#define true 1
enum { P4QOL_NEVER_TIRED = 4, P4QOL_SHARED_EXP, P4QOL_HIGHEST_FLOOR, P4QOL_NIGHT_SHOPS };
static int sOn[16];
static int p4qol_on(int id) { return sOn[id]; }
static int sFail;
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); sFail = 1; } } while (0)
'''

units = {}

# ---- never tired ----
units["tired"] = PRELUDE + r'''
enum { PHYSICAL_CONDITION_NORMAL, PHYSICAL_CONDITION_GOOD, PHYSICAL_CONDITION_GREAT, PHYSICAL_CONDITION_TIRED, PHYSICAL_CONDITION_SLIGHTLY_SICK, PHYSICAL_CONDITION_SICK };
enum { FLD_MAJOR_DUNGEON = 32 };
typedef struct { int fldMajorId; } Scene; static Scene sScene; static Scene* gMtScene = &sScene;
static int sCounter, sCondition;
static void datAddFatigueCounter(int pc, int d) { (void)pc; sCounter += d; if (sCounter < 0) sCounter = 0; }
static int datGetFatigueCounter(int pc) { (void)pc; return sCounter; }
static void datSetPhysicalCondition(int pc, int c) { (void)pc; sCondition = c; }
static int datGetPhysicalCondition(int pc) { (void)pc; return sCondition; }
typedef struct { int id; } Unit; typedef struct { Unit* unit; } DatUnitGenusBase;

static void drainNew(int pcId) { ''' + drain[1] + r''' }
static int zeroNew(int memberId) { int next = 0; ''' + zero[1] + r''' next = 3; } return next; }
static int floorNew(DatUnitGenusBase* genusBase) { u16 pcId; ''' + floor[1] + r''' return 1000; }
static void scriptNew(int pcId, int condition) { ''' + script[1] + r''' }

int main(void)
{
    Unit u = { 2 }; DatUnitGenusBase g = { &u };
    int on;
    for (on = 0; on < 2; on++) {
        sOn[P4QOL_NEVER_TIRED] = on;
        sCounter = 5; drainNew(2); CHECK(sCounter == (on ? 5 : 4));
        sCounter = 0; CHECK(zeroNew(2) == (on ? 0 : 3));
        sCounter = 5; sCondition = 0; floorNew(&g); CHECK(sCounter == (on ? 5 : 4));
        /* the lobby's script: TIRED after a knock-out is left out; what the story sets elsewhere, and every other condition, is not */
        sScene.fldMajorId = FLD_MAJOR_DUNGEON; sCondition = 0; scriptNew(2, PHYSICAL_CONDITION_TIRED); CHECK(sCondition == (on ? 0 : PHYSICAL_CONDITION_TIRED));
        sCondition = 0; scriptNew(2, PHYSICAL_CONDITION_SICK); CHECK(sCondition == PHYSICAL_CONDITION_SICK);
        sScene.fldMajorId = 12; sCondition = 0; scriptNew(1, PHYSICAL_CONDITION_TIRED); CHECK(sCondition == PHYSICAL_CONDITION_TIRED);
    }
    return sFail;
}
'''

# ---- night shops ----
units["night"] = PRELUDE + r'''
enum { CALENDAR_TIME_AFTER_SCHOOL = 5, CALENDAR_TIME_EVENING = 6, CALENDAR_TIME_DARK_HOUR = 8, FLD_MAJOR_PAULOWNIA_MALL = 8 };
typedef struct { int fldMajorId; } Scene; static Scene sScene; static Scene* gMtScene = &sScene;
typedef struct { char scrName[24]; } ScrData; static ScrData sScr; static ScrData* sCurrScript = &sScr;
''' + helper + r'''
static u32 sTime, sAnswer;
static u32 datGetTime(void) { return sTime; }
static void scrSetIntReturnVal(u32 v) { sAnswer = v; }
static void getTime(void) { ''' + night[1] + r''' }

static u32 ask(const char* proc, int major, u32 time)
{
    strcpy(sScr.scrName, proc); sScene.fldMajorId = major; sTime = time; getTime(); return sAnswer;
}

int main(void)
{
    int on;
    for (on = 0; on < 2; on++) {
        sOn[P4QOL_NIGHT_SHOPS] = on;
        CHECK(ask("police_box", 8, 6) == (on ? 5u : 6u));
        CHECK(ask("accessory_shop", 8, 6) == (on ? 5u : 6u));
        CHECK(ask("police_box", 8, 8) == 8 && ask("police_box", 8, 5) == 5);
        CHECK(ask("drugstore", 8, 6) == 6 && ask("police_box_x", 8, 6) == 6 && ask("police", 8, 6) == 6);
        CHECK(ask("police_box", 5, 6) == 6);
    }
    return sFail;
}
'''

# ---- shared EXP ----
units["exp"] = PRELUDE + r'''
enum { PC_NONE, PC_HERO, PC_YUKARI, PC_AIGIS, PC_MITSURU, PC_JUNPEI, PC_FUUKA, PC_AKIHIKO, PC_KEN, PC_SHINJIRO_OR_METIS, PC_KOROMARU };
enum { FLG_NAVI_FUUKA = 320, FLG_NAVI_MITSURU = 321, FLG_PARTY_CHECK_YUKARI = 322 };
static int sFlag[1024], sParty[4], sGot[16], sGiven;
static int datGetFlag(int f) { return sFlag[f]; }
static s16 datGetPartyId(int i) { return (s16)sParty[i]; }
static int datGetLevel(int pc) { return 10 + pc; }
static int sScenario;
static u32 datGetScenarioMode(void) { return (u32)sScenario; }
static int brDataAdjustExperience(int level, int enemy, int amount, int encount, int units) { (void)enemy; (void)encount; (void)units; return amount * 100 + level; }
static void brfAddFriendExperience(int pc, int exp) { sGot[pc] += exp; sGiven++; }
typedef struct { u16 partyIds[4]; int partyIdCount, rewardEnemyLevel, expAmount, encountId, expUnitCount; } Work;
static void shared(Work* work) { s32 n, m; ''' + share + r''' }

int main(void)
{
    Work w = { { PC_AIGIS }, 1, 20, 7, 0, 4 };
    int i;
    /* the team of the night: Yukari, Aigis, Mitsuru, Junpei, Akihiko, Koromaru; in the fight's party the hero, Aigis (standing) and Junpei (knocked out) */
    for (i = 0; i < 8; i++) sFlag[FLG_PARTY_CHECK_YUKARI + i] = 0;
    sFlag[322] = sFlag[323] = sFlag[324] = sFlag[325] = sFlag[326] = sFlag[329] = 1;
    sParty[0] = PC_HERO; sParty[1] = PC_AIGIS; sParty[2] = PC_JUNPEI;
    sOn[P4QOL_SHARED_EXP] = 0; shared(&w); CHECK(sGiven == 0);
    sOn[P4QOL_SHARED_EXP] = 1; shared(&w);
    CHECK(sGiven == 4 && sGot[PC_YUKARI] == 712 && sGot[PC_MITSURU] == 714 && sGot[PC_AKIHIKO] == 717 && sGot[PC_KOROMARU] == 720);
    CHECK(sGot[PC_HERO] == 0 && sGot[PC_AIGIS] == 0 && sGot[PC_JUNPEI] == 0 && sGot[PC_FUUKA] == 0 && sGot[PC_KEN] == 0 && sGot[PC_SHINJIRO_OR_METIS] == 0);
    /* Mitsuru gets none while she is the navigator */
    memset(sGot, 0, sizeof sGot); sGiven = 0; sFlag[FLG_NAVI_MITSURU] = 1; shared(&w);
    CHECK(sGiven == 3 && sGot[PC_MITSURU] == 0);
    /* The Answer: Fuuka's list as her script builds it, not the party screen's flags (here all of those are set): Yukari, Akihiko, Ken, Metis; Junpei and Koromaru after 734; Mitsuru after 722 too */
    sScenario = 1; sFlag[FLG_NAVI_MITSURU] = 0; for (i = 0; i < 8; i++) sFlag[FLG_PARTY_CHECK_YUKARI + i] = 1;
    sParty[0] = PC_HERO; sParty[1] = PC_NONE; sParty[2] = PC_NONE; w.partyIdCount = 0;
    memset(sGot, 0, sizeof sGot); sGiven = 0; shared(&w); CHECK(sGiven == 4 && sGot[PC_YUKARI] != 0 && sGot[PC_AKIHIKO] != 0 && sGot[PC_KEN] != 0 && sGot[PC_SHINJIRO_OR_METIS] != 0);
    sFlag[734] = 1; memset(sGot, 0, sizeof sGot); sGiven = 0; shared(&w); CHECK(sGiven == 6 && sGot[PC_JUNPEI] != 0 && sGot[PC_KOROMARU] != 0 && sGot[PC_MITSURU] == 0);
    sFlag[722] = 1; memset(sGot, 0, sizeof sGot); sGiven = 0; shared(&w); CHECK(sGiven == 7 && sGot[PC_AIGIS] == 0 && sGot[PC_MITSURU] != 0);
    /* the team has split: nobody is waiting */
    sFlag[728] = 1; memset(sGot, 0, sizeof sGot); sGiven = 0; shared(&w); CHECK(sGiven == 0);
    return sFail;
}
'''

# ---- highest floor ----
units["floor"] = PRELUDE + r'''
typedef struct { int dummy; } KwlnTask;
typedef struct { u32 floor, entryId; } SeqDungeon;
enum { FLG_KEEP_SMAP_MARKED_CELLS = 5140, HSND_BANK_SPU_BSE = 1, ADMINI_SEQ_DUNGEON = 5 };
static int sAux8, sFloor, sTimer, sFadeDone, sTasks, sAdvances, sChanges, sChangedTo, sBgm, sFades, sSuspends;
static const char* sProc; static KwlnTask sScreen;
KwlnTask* gStratumPartsTask;
static int p4qol_script_is(const char* n) { return strcmp(n, sProc) == 0; }
static u32 scrGetCmdTimer(void) { return (u32)sTimer; }
static s32 datGetAuxData(s32 i) { return i == 8 ? sAux8 : -1; }
static u32 K_FldDungeon_GetCurrentFloor(void) { return (u32)sFloor; }
static KwlnTask* Y_StParts_CreateStratumPartsProcTask(KwlnTask* p, u8 mode, u8 flag) { (void)p; (void)flag; sTasks += mode == 1; return &sScreen; }
static void Y_StParts_FreeStratumCfg(void) {}
static u32 H_Fade_IsIdleOrHolding(void) { return (u32)sFadeDone; }
static void H_Fade_FadeOut(void) { sFades++; }
static void H_Fade_SetType(int t) { (void)t; }
static void H_Fade_SetDuration(int d) { (void)d; }
/* 3108: the flag the entrance reads to send knocked-out and tired friends home (F032 f032_002_init; the floors the game climbs to set it) */
static int sLobbyFlag;
static void datSetFlag(int f, int v) { if (f == 3108) sLobbyFlag = v; }
static void H_Snd_PlaySeCue(int a, int b, int c, int d) { (void)a; (void)b; (void)c; (void)d; }
static void clndStopActionTask(void) {}
void adminiChangeSeq(signed char id, void* data, unsigned size, unsigned char flag) { (void)size; (void)flag; if (id == ADMINI_SEQ_DUNGEON) { sChanges++; sChangedTo = (int)((SeqDungeon*)data)->floor; } }
static void K_FldUnit_SuspendThinkTasks(void) { sSuspends++; }
static void K_FldDungeon_BeginNextFloor(void) { sAdvances++; }
static void K_FldFrame_StartFieldBgm(void) { sBgm++; }
''' + stairs + r'''

static void reset(const char* proc, int aux, int floor)
{
    sProc = proc; sAux8 = aux; sFloor = floor; sTimer = 0; sFadeDone = 0; sTasks = sAdvances = sChanges = sChangedTo = sBgm = sFades = sLobbyFlag = 0;
}
/* one run of the script's command: a frame each time it yields; `pick` is what the screen leaves behind when it closes on the third frame */
static int run(int pick)
{
    int frame;
    for (frame = 0; frame < 20; frame++) {
        sTimer = frame;
        if (K_Cmd_ADVANCE_DUNGEON_FLOOR()) return frame + 1;
        if (frame == 2) { p4qolStairsPick = pick; gStratumPartsTask = NULL; }
        if (frame == 5) sFadeDone = 1;
    }
    return -1;
}

int main(void)
{
    /* off: the retail step at once */
    sOn[P4QOL_HIGHEST_FLOOR] = 0; reset("start_exploration", 90, 1); CHECK(run(0) == 1 && sAdvances == 1 && sTasks == 0);
    sOn[P4QOL_HIGHEST_FLOOR] = 1;
    /* nothing above 2F, another floor, another script: the retail step */
    reset("start_exploration", 2, 1); CHECK(run(0) == 1 && sAdvances == 1 && sTasks == 0);
    reset("start_exploration", 90, 7); CHECK(run(0) == 1 && sAdvances == 1 && sTasks == 0);
    reset("call_next_level", 90, 1); CHECK(run(0) == 1 && sAdvances == 1 && sTasks == 0);
    /* the list: 2F is the retail step */
    reset("start_exploration", 90, 1); CHECK(run(2) > 1 && sTasks == 1 && sAdvances == 1 && sChanges == 0 && p4qolStairsHighest == 90 && p4qolStairsMenu == 0);
    CHECK(sLobbyFlag == 0);   /* 2F: the game's own climb sets it */
    /* the highest floor: a fade, then the change */
    reset("start_exploration", 90, 1); CHECK(run(90) > 4 && sFades == 1 && sChanges == 1 && sChangedTo == 90 && sAdvances == 0 && sBgm == 0);
    CHECK(sLobbyFlag == 1);   /* the jump passes over the floors that would set it */
    /* Circle: he stays, the music comes back */
    reset("start_exploration", 90, 1); CHECK(run(0) > 1 && sBgm == 1 && sAdvances == 0 && sChanges == 0 && sLobbyFlag == 0);
    /* never past 262F */
    reset("start_exploration", 264, 1); CHECK(run(262) > 1 && p4qolStairsHighest == 262 && sChangedTo == 262);
    return sFail;
}
'''

# the list of the stairs, for every block of the tower: the two rows, where the cursor starts, and that either row can be chosen. The game's own lines decide the last
# (decomp/src/Yajima/y_stparts.c, compiled as they stand): on Cross the Terminal remembers the floor it has as "current", takes the row, and closes without a choice when
# the two are equal. The current floor must be the entrance's own entry (block 1, floor 1: the floor he stands on), which no row has; the list's search for a row
# with the current floor, which would never end then, must not run.
terminal = open(os.path.join(src, "decomp/src/Yajima/y_stparts.c"), encoding="utf-8", errors="surrogateescape").read()


def between(first, last):
    assert terminal.count(first) == 1, first
    a = terminal.index(first)
    return terminal[a:terminal.index(last, a) + len(last)]


search = between("void Y_StParts_MoveCursorToSelectedFloor(KwlnTask *task)\n{", "\n}\n")
cross = between("work->previousBlock = gYStratumCfg->selectedBlock;", "gYStratumCfg->selectedFloor = gYStratumCfg->entry[work->cursor + work->scroll].floor;")
same = "work->previousBlock == gYStratumCfg->selectedBlock && work->previousFloor == gYStratumCfg->selectedFloor"
assert terminal.count("} else if (%s) {" % same) == 1
points = between("static const YStratumCfgEntry sStratumCfgEntryTable[30] = {", "\n};\n")
cursor = pick("highest_floor", "src/Yajima/y_stparts.c", "Y_StParts_MoveCursorToSelectedFloor(task);")[1]
choose = pick("highest_floor", "src/Yajima/y_stparts.c", "work->scriptTask = NULL;")[1]
units["list"] = PRELUDE + r'''
#include <stdlib.h>
typedef struct { float x, y; } RwV2d;
typedef struct { void* workData; } KwlnTask;
typedef struct { s8 block; s8 unused; s16 floor; } YStratumCfgEntry;
typedef struct { int cursor, scroll, listCount, iconCount, state, previousBlock, previousFloor, markerFromBlock, markerToBlock; RwV2d cursorPos; void* scriptTask; } YMapMemberWork;
static struct { YStratumCfgEntry entry[64]; int entryCount, selectedBlock, selectedFloor; } sCfg, *gYStratumCfg = &sCfg;
static YMapMemberWork sWork, *work = &sWork;
static KwlnTask sTask = { &sWork }, *task = &sTask;
static int p4qolStairsHighest, p4qolStairsMenu, p4qolStairsPick, sSteps;
static RwV2d Y_StParts_GetEntryCursorPos(KwlnTask* t, int row)
{
    RwV2d at = {0.0f, (float)row};
    (void)t;
    if (++sSteps > 100) { printf("FAIL: the list's own search for the current floor never ends\n"); exit(1); }
    return at;
}
''' + points + search + listrows + r'''
/* the list opens: the game's lines at the end of its set-up */
static void openList(void)
{
''' + cursor + r'''
}
static void chooseRow(void)
{
    do {
''' + choose + r'''
    } while (0);
}
/* Cross on the row under the cursor: what the stairs get back (0: the list closed without a choice) */
static int crossNow(void)
{
    p4qolStairsPick = 0;
''' + cross + r'''
    if (''' + same + r''') return 0;
    chooseRow();
    return p4qolStairsPick;
}

static int sTried;
static void tryHighest(int highest)
{
    /* the block whose tab the retail list puts this floor under */
    static const int first[] = {1, 17, 65, 115, 165, 215};
    int block, row, i;
    for (block = 1, i = 1; i < 6; i++) if (highest >= first[i]) block = i + 1;
    for (row = 0; row < 2; row++) {
        int got, want = row == 0 ? 2 : highest;
        memset(&sCfg, 0, sizeof sCfg); memset(&sWork, 0, sizeof sWork); sSteps = 0; sTried++;
        p4qolStairsMenu = 1; p4qolStairsHighest = highest; p4qolStairsRows();
        CHECK(sCfg.entryCount == 2 && sCfg.entry[0].floor == 2 && sCfg.entry[0].block == 1 && sCfg.entry[1].floor == highest && sCfg.entry[1].block == block);
        work->listCount = work->iconCount = sCfg.entryCount;
        openList();
        CHECK(work->cursor == 1 && work->scroll == 0);
        work->cursor = row;
        got = crossNow();
        if (got != want) { if (!sFail) printf("FAIL: highest %dF, chose %dF: the stairs got %d\n", highest, want, got); sFail = 1; }
    }
}

int main(void)
{
    static const int first[] = {2, 17, 65, 115, 165, 215, 262};
    int i, d;
    /* every access point of the retail list, the first floor of each block, and the floor on either side of each */
    for (i = 0; i < 30; i++)
        for (d = -1; d <= 1; d++) {
            int highest = sStratumCfgEntryTable[i].floor + d;
            if (sStratumCfgEntryTable[i].floor > 0 && highest > 2 && highest <= 262) tryHighest(highest);
        }
    for (i = 0; i < 7; i++)
        for (d = -1; d <= 1; d++) {
            int highest = first[i] + d;
            if (highest > 2 && highest <= 262) tryHighest(highest);
        }
    CHECK(sTried > 150);
    /* the entrance's own entry is what is current: no row has it */
    p4qolStairsMenu = 1; p4qolStairsHighest = 90; p4qolStairsRows();
    CHECK(sStratumCfgEntryTable[0].block == 1 && sStratumCfgEntryTable[0].floor == 1 && sCfg.selectedBlock == 1 && sCfg.selectedFloor == 1);
    /* the retail Terminal, not the stairs' question: its search still puts the cursor on the current floor */
    memset(&sCfg, 0, sizeof sCfg); memset(&sWork, 0, sizeof sWork); sSteps = 0; p4qolStairsMenu = 0;
    sCfg.entryCount = 3; sCfg.entry[0].floor = 1; sCfg.entry[1].floor = 14; sCfg.entry[2].floor = 25; sCfg.selectedFloor = 25;
    work->listCount = work->iconCount = 3;
    openList();
    CHECK(sCfg.entry[work->cursor + work->scroll].floor == 25 && sSteps > 0);
    return sFail;
}
'''

# ---- quick travel ----
press = pick("quick_travel", "src/Kosaka/Field/k_event.c", "K_FldEvent_AreOrdersAllowed() == 1")
inc = open(os.path.join(src, "include/p4pc/qtravel_game.inc"), encoding="utf-8").read()
ready = inc[inc.index("static s32 p4qtravel_ready(void)"):]
ready = ready[:ready.index("\n}\n") + 3]
units["quicktravel"] = PRELUDE + r'''
enum { P4QOL_QUICK_TRAVEL = 1, HPAD_PORT_1 = 0, HPAD_BTN_SQUARE = 0x80, FLDEVENT_TYPE_OBJ_INTERACT = 6 };
static struct { struct { int justPressed; } btn; } gPads[1];
static int sAllowed, sAsked, sPressed, sOpens;
static int K_FldEvent_AreOrdersAllowed(void) { sAsked++; return sAllowed; }
static int p4qtravel_press(int* task) { sPressed++; if (sOpens) *task = 1; return sOpens; }
static struct { int objScrTask, promptShown, eventType; } sWork, *work = &sWork;
''' + ready + r'''

/* 1 the list opened, 2 the party's orders (the retail branch), 0 neither */
static int run(int square, int allowed)
{
    int branch = 0;
    gPads[0].btn.justPressed = square ? HPAD_BTN_SQUARE : 0; sAllowed = allowed; sAsked = sPressed = 0; memset(&sWork, 0, sizeof sWork);
    if (0) {
''' + press[1] + r'''        branch = 2;
    }
    return sWork.eventType == FLDEVENT_TYPE_OBJ_INTERACT ? 1 : branch;
}

int main(void)
{
    int square, allowed;
    sOpens = 1;
    for (square = 0; square < 2; square++) {
        for (allowed = 0; allowed < 2; allowed++) {
            sOn[P4QOL_QUICK_TRAVEL] = 0; CHECK(run(square, allowed) == (square && allowed ? 2 : 0) && sPressed == 0 && sAsked == square);
            sOn[P4QOL_QUICK_TRAVEL] = 1; CHECK(run(square, allowed) == (square ? (allowed ? 2 : 1) : 0) && sPressed == (square && !allowed));
        }
    }
    sOpens = 0; CHECK(run(1, 0) == 0 && sWork.objScrTask == 0);
    return sFail;
}
'''

failed = 0
for name, code in units.items():
    c = os.path.join(out, "qol_%s.c" % name)
    exe = os.path.join(out, "qol_%s" % name)
    open(c, "w", encoding="utf-8", errors="surrogateescape").write(code)
    build = subprocess.run([cc, "-std=gnu11", "-w", "-o", exe, c])
    if build.returncode != 0:
        print("qol_hooks_test: %s does not compile" % name)
        failed += 1
        continue
    if subprocess.run([exe]).returncode != 0:
        failed += 1
        print("qol_hooks_test: %s FAILED" % name)
    else:
        print("qol_hooks_test: %s ok" % name)
sys.exit(1 if failed else 0)
