/* "Choose skills" (docs/EXTRAS.md), the part that lives with the fusion screens. The rows of config/mirror_fixes_late.txt put it into the
 * facility unit, so it asks the game's own weight function and draws with the game's own pieces.
 *
 * The game draws the inherited skills as ever (fclCombineInheritSkills, 0x003D74F0: the same RpRandom draws, the same number of
 * skills). When the confirm screen opens, Igor asks, and the player marks that many skills, out of exactly those the draw could have
 * given; the marked ones take the drawn skills' place. Everything after that (accident, Wild Card, Heart Item, Social Link
 * experience) is the game's and works on the chosen skills. With the switch off p4qolSkillsBegin() returns at its first question and
 * nothing else here runs. (A *_game.inc file is pasted into the mirror unit by tools/gen_port.py, so that the 64-bit builds rewrite
 * its guest pointers like the unit's own.) */
#include "itfMesManager.h"
#include "p4pc/qol.h"
#include "p4pc/qol_skills_rule.h"

#define P4QOL_PICK_ROWS 5       /* rows of the list on screen; a scroll bar when there are more skills */
#define P4QOL_PICK_ASK_RECORD 17 /* msg_COMBINE_TALK000: in the facility's messages, never opened by the game */
#define P4QOL_PICK_FULL_FRAMES 90 /* how long "no free place" stands where the skill's help was */

enum { P4QOL_PICK_ASK, P4QOL_PICK_LIST, P4QOL_PICK_CARD };

typedef struct {
    FclList *list; /* the fusion list whose confirm screen is choosing, NULL: nobody */
    u8 *record;    /* Igor's question while it is up (its own memory) */
    ItfMesTextRecord *kept; /* what the record slot held before */
    u16 ids[P4QOL_SKILL_CANDIDATES];
    u16 picks[P4QOL_SKILL_SLOTS];
    s32 phase;
    s32 count;  /* candidates */
    s32 need;   /* how many the game drew */
    s32 made;   /* how many are marked */
    s32 cursor; /* row of the list */
    s32 top;    /* first row on screen */
    s32 frames; /* since the screen (or the list) opened */
    s32 full;   /* frames left of the "no free place" line */
} P4QolSkillPick;

static P4QolSkillPick sP4QolPick;

/* the candidate under the cursor, or row `i` of the list; the mask keeps the index inside the array for the compiler too */
#define P4QOL_PICK_ID(i) (sP4QolPick.ids[(u32)(i) & (P4QOL_SKILL_CANDIDATES - 1)])

/* Igor's question, in the message window's own text format (the codes before and after are those of his other lines). */
static const char sP4QolPickAsk[] = "\xf2\x08\xff\xff\xf1\x3f"
                                    "Which of their skills shall pass\non to this Persona?\n\xf1\x04";

/* The result's card shows the fusion's own skills and the marked ones, as inherited. */
static void p4qolSkillsShow(FclList *work)
{
    u16 skills[P4QOL_SKILL_SLOTS];
    u16 marks[P4QOL_SKILL_SLOTS];

    memcpy(skills, work->fusion.persona.skills, sizeof(skills));
    memcpy(marks, work->fusion.inherited, sizeof(marks));
    p4qolSkillApply(skills, marks, sP4QolPick.picks, sP4QolPick.made);
    memcpy(work->confirm.fusion.persona.skills, skills, sizeof(skills));
    memcpy(work->confirm.fusion.inherited, marks, sizeof(marks));
    memcpy(work->confirm.result_detail.skills, skills, sizeof(skills));
    psStatusSetPreview(work->confirm.statusPanel, &work->confirm.result_detail, &work->confirm.fusion);
}

static ItfMesTextRecord **p4qolSkillsRecordSlot(void)
{
    BmdHeader *bmd = ((FclCombineMain *)nmSeqGetExtra(fclCombineGetContext()))->message;

    if (bmd == NULL || bmd->entryCount <= P4QOL_PICK_ASK_RECORD || bmd->entries[P4QOL_PICK_ASK_RECORD].kind != 0) {
        return NULL;
    }
    return (ItfMesTextRecord **)&bmd->entries[P4QOL_PICK_ASK_RECORD].data;
}

/* Puts Igor's question into the facility's unused record and opens it in the game's message window. */
static void p4qolSkillsAsk(void)
{
    ItfMesTextRecord **slot = p4qolSkillsRecordSlot();
    ItfMesTextRecord *record;
    ItfMesTextRecord *spoken;
    u8 *memory;

    sP4QolPick.phase = P4QOL_PICK_LIST;
    if (slot == NULL) {
        return;
    }
    memory = RwMalloc(sizeof(ItfMesTextRecord) + sizeof(sP4QolPickAsk), 0x40000);
    if (memory == NULL) {
        return;
    }
    memset(memory, 0, sizeof(ItfMesTextRecord) + sizeof(sP4QolPickAsk));
    record = (ItfMesTextRecord *)memory;
    spoken = *(slot - (P4QOL_PICK_ASK_RECORD - FCL_COMBINE_MSG_ALREADY_OWNED) * 2); /* a line Igor says: its speaker */
    memcpy(record->pad_00, "p4qol_skills", 13);
    record->count = 1;
    record->labelIndex = spoken->labelIndex;
    record->texts[0] = memory + sizeof(ItfMesTextRecord);
    memcpy(record->texts[0], sP4QolPickAsk, sizeof(sP4QolPickAsk));
    sP4QolPick.record = memory;
    sP4QolPick.kept = *slot;
    *slot = record;
    nmMesWindowRequestCurrentMessage(P4QOL_PICK_ASK_RECORD);
    sP4QolPick.phase = P4QOL_PICK_ASK;
}

static void p4qolSkillsAskDone(void)
{
    ItfMesTextRecord **slot = p4qolSkillsRecordSlot();

    nmMesWindowCloseCurrentAndReleaseRowText();
    if (slot != NULL) {
        *slot = sP4QolPick.kept;
    }
    RwFree(sP4QolPick.record);
    sP4QolPick.record = NULL;
    sP4QolPick.phase = P4QOL_PICK_LIST;
    sP4QolPick.frames = 0;
}

/* The confirm screen of `work` was just set up: choose first, when there is a choice. */
static void p4qolSkillsBegin(FclList *work)
{
    unsigned short before[P4QOL_SKILL_SLOTS];
    int weights[P4QOL_SKILL_CANDIDATES];
    s32 i;

    sP4QolPick.list = NULL;
    if (!p4qol_on(P4QOL_CHOOSE_SKILLS)) {
        return;
    }
    /* The game refuses these two on Yes (fclCombineConfirmUpdate's notices): nothing to choose. */
    if ((work->fusion.flags & FCL_RESULT_ABOVE_LEVEL) != 0 ||
        fclCombineIsResultOwned(&work->fusion, work->picked, work->ingredientCount) != 0) {
        return;
    }
    sP4QolPick.need = p4qolSkillDrawn(work->fusion.inherited);
    if (sP4QolPick.need == 0 || work->ingredientCount > 8) {
        return;
    }
    p4qolSkillBefore(work->fusion.persona.skills, work->fusion.inherited, before);
    sP4QolPick.count = 0;
    for (i = 0; i < work->ingredientCount; i++) {
        sP4QolPick.count = p4qolSkillCollect(work->picked[i]->skills, before, sP4QolPick.ids, sP4QolPick.count, P4QOL_SKILL_CANDIDATES);
    }
    for (i = 0; i < sP4QolPick.count && i < P4QOL_SKILL_CANDIDATES; i++) {
        weights[i] = fclCombineSkillWeight(&work->fusion.persona, sP4QolPick.ids[i]);
    }
    sP4QolPick.count = p4qolSkillKeep(sP4QolPick.ids, weights, sP4QolPick.count);
    if (sP4QolPick.count <= sP4QolPick.need) {
        return; /* every skill that can pass on does */
    }
    sP4QolPick.list = work;
    sP4QolPick.made = 0;
    sP4QolPick.full = 0;
    sP4QolPick.cursor = 0;
    sP4QolPick.top = 0;
    sP4QolPick.frames = 0;
    p4qolSkillsShow(work);
    printf("p4qol: choose_skills: %d of %d for persona %d (drawn", sP4QolPick.need, sP4QolPick.count, work->fusion.persona.id);
    for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
        if (work->fusion.inherited[i] != 0) {
            printf(" %d", work->fusion.inherited[i]);
        }
    }
    printf(", offered");
    for (i = 0; i < sP4QolPick.count; i++) {
        printf(" %d", P4QOL_PICK_ID(i));
    }
    printf(")\n");
    p4qolSkillsAsk();
}

static s32 p4qolSkillPicked(u16 skill)
{
    s32 i;

    for (i = 0; i < sP4QolPick.made && i < P4QOL_SKILL_SLOTS; i++) {
        if (sP4QolPick.picks[i] == skill) {
            return i;
        }
    }
    return -1;
}

static void p4qolSkillsScroll(void)
{
    if (sP4QolPick.cursor < sP4QolPick.top) {
        sP4QolPick.top = sP4QolPick.cursor;
    }
    if (sP4QolPick.cursor >= sP4QolPick.top + P4QOL_PICK_ROWS) {
        sP4QolPick.top = sP4QolPick.cursor - P4QOL_PICK_ROWS + 1;
    }
}

/* Cross on the list: mark or unmark. With the last mark the fusion gets the marked skills and the card waits for Igor's Yes/No. */
static void p4qolSkillsMark(FclList *work)
{
    const u16 skill = P4QOL_PICK_ID(sP4QolPick.cursor);
    const s32 at = p4qolSkillPicked(skill);
    s32 i;

    if (at < 0 && sP4QolPick.made >= sP4QolPick.need) { /* every place is taken: the game's "no" and a line */
        H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_ERROR);
        sP4QolPick.full = P4QOL_PICK_FULL_FRAMES;
        printf("p4qol: choose_skills: no free place for %d\n", skill);
        return;
    }
    sP4QolPick.full = 0;
    H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_CONFIRM);
    if (at >= 0) {
        for (i = at + 1; i < sP4QolPick.made && i < P4QOL_SKILL_SLOTS; i++) {
            sP4QolPick.picks[i - 1] = sP4QolPick.picks[i];
        }
        sP4QolPick.made--;
    } else if (sP4QolPick.made < P4QOL_SKILL_SLOTS) {
        sP4QolPick.picks[sP4QolPick.made++] = skill;
    }
    p4qolSkillsShow(work);
    printf("p4qol: choose_skills: %s %d, %d of %d\n", at >= 0 ? "unmarked" : "marked", skill, sP4QolPick.made, sP4QolPick.need);
    if (sP4QolPick.made >= sP4QolPick.need) {
        p4qolSkillApply(work->fusion.persona.skills, work->fusion.inherited, sP4QolPick.picks, sP4QolPick.made);
        sP4QolPick.phase = P4QOL_PICK_CARD;
        printf("p4qol: choose_skills: chosen");
        for (i = 0; i < sP4QolPick.made && i < P4QOL_SKILL_SLOTS; i++) {
            printf(" %d", sP4QolPick.picks[i]);
        }
        printf("\n");
    }
}

/* One frame of the choice. 1: the confirm screen's own input waits; 0: the confirm screen runs. */
static s32 p4qolSkillsStep(FclList *work)
{
    FclSelection *confirm;
    u32 pressed;
    u32 repeated;

    if (sP4QolPick.list != work) {
        return 0;
    }
    confirm = &work->confirm;
    pressed = gPads[HPAD_PORT_1].btn.justPressed | gPads[HPAD_PORT_1].virtualBtn.justPressed;
    repeated = gPads[HPAD_PORT_1].btn.justPressedRepeat | gPads[HPAD_PORT_1].virtualBtn.justPressedRepeat;
    if (sP4QolPick.phase == P4QOL_PICK_ASK) {
        if (nmMesWindowCurrentOpenState() == 0) {
            p4qolSkillsAskDone();
        }
        return 1;
    }
    if (sP4QolPick.phase == P4QOL_PICK_CARD) {
        /* Circle on the finished card: back to the list, the marks kept */
        if (confirm->state == FCL_CONFIRM_STATE_INPUT && confirm->current_choice_index == confirm->result_choice_index &&
            (pressed & HPAD_BTN_CIRCLE) != 0) {
            H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_CANCEL);
            sP4QolPick.phase = P4QOL_PICK_LIST;
            sP4QolPick.frames = 0;
            return 1;
        }
        return 0;
    }
    if (sP4QolPick.frames < 8) { /* the card or the list is still coming in */
        sP4QolPick.frames++;
        return 1;
    }
    if ((pressed & (HPAD_BTN_L1 | HPAD_BTN_R1)) != 0) { /* look through the parents' cards, as on the confirm screen */
        H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_PAGE);
        confirm->current_choice_index += (pressed & HPAD_BTN_R1) != 0 ? 1 : -1;
        if (confirm->current_choice_index < 0) {
            confirm->current_choice_index = confirm->result_choice_index;
        } else if (confirm->current_choice_index > confirm->result_choice_index) {
            confirm->current_choice_index = 0;
        }
    } else if (confirm->current_choice_index != confirm->result_choice_index) {
        if ((pressed & (HPAD_BTN_CROSS | HPAD_BTN_CIRCLE)) != 0) {
            H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_CANCEL);
            confirm->current_choice_index = confirm->result_choice_index;
        }
    } else if ((repeated & (HPAD_BTN_UP | HPAD_BTN_DOWN)) != 0) {
        H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_CURSOR);
        sP4QolPick.cursor += (repeated & HPAD_BTN_DOWN) != 0 ? 1 : sP4QolPick.count - 1;
        sP4QolPick.cursor %= sP4QolPick.count;
        sP4QolPick.full = 0;
        p4qolSkillsScroll();
    } else if ((repeated & (HPAD_BTN_LEFT | HPAD_BTN_RIGHT)) != 0) {
        H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_PAGE);
        sP4QolPick.cursor += (repeated & HPAD_BTN_RIGHT) != 0 ? P4QOL_PICK_ROWS : -P4QOL_PICK_ROWS;
        sP4QolPick.full = 0;
        if (sP4QolPick.cursor < 0) {
            sP4QolPick.cursor = 0;
        } else if (sP4QolPick.cursor >= sP4QolPick.count) {
            sP4QolPick.cursor = sP4QolPick.count - 1;
        }
        p4qolSkillsScroll();
    } else if ((pressed & HPAD_BTN_CROSS) != 0) {
        p4qolSkillsMark(work);
    } else if ((pressed & HPAD_BTN_CIRCLE) != 0) {
        H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, NMUI_SOUND_CANCEL);
        if (sP4QolPick.made > 0) {
            sP4QolPick.made--;
            sP4QolPick.full = 0;
            printf("p4qol: choose_skills: taken back, %d of %d\n", sP4QolPick.made, sP4QolPick.need);
            p4qolSkillsShow(work);
        } else {
            /* the confirm screen's own Back: nothing paid, the last parent is unpicked */
            sP4QolPick.list = NULL;
            confirm->state = FCL_CONFIRM_STATE_FINISH;
            return 0;
        }
    }
    return 1;
}

/* The green "inherited" line of the empty slots the marked skills will go to. */
static void p4qolSkillsDrawOpenSlots(FclList *work)
{
    s32 left = sP4QolPick.need - sP4QolPick.made;
    s32 slot;

    for (slot = 0; slot < P4QOL_SKILL_SLOTS && left > 0; slot++) {
        if (work->confirm.fusion.persona.skills[slot] == 0) {
            campD8DrawSprite(NULL, gCampResources[CAMP_RES_MAIN05], 0x19, (f32)(39 + (slot / 4) * 190),
                             (f32)(332 + (slot % 4) * 24), 0, 0.0f);
            left--;
        }
    }
}

/* Drawn after the card (psStatusUpdateDrawHighTask); `status` is the status screen's sprite pack. */
void p4qolSkillsDraw(void *status)
{
    char text[64];
    FclList *work = sP4QolPick.list;
    s32 row;

    if (work == NULL || sP4QolPick.phase == P4QOL_PICK_CARD ||
        work->confirm.current_choice_index != work->confirm.result_choice_index) {
        return;
    }
    p4qolSkillsDrawOpenSlots(work);
    if (sP4QolPick.phase != P4QOL_PICK_LIST || sP4QolPick.frames < 4) {
        return;
    }
    /* the dark band of the status screen, behind the list and its help */
    for (row = 0; row < 2; row++) {
        psStatusDrawSprite(0, 98, 0.0f, 0xffffffffu, 5, 0, 0, 0.0f, 640.0f / 363.0f, 172.0f / 62.0f, status);
    }
    /* the title, on the Velvet Room's selected row */
    fclDrawPackSpriteEx(-8, 27, 0.0f, 255, 0x58, 1, 0, 0, 0.0f, 0.72f, 1.0f);
    fclDrawPackSpriteEx(-8, 27, 0.0f, 255, 0x59, 1, 0, 0, 0.0f, 0.72f, 1.0f);
    sprintf(text, "Choose skills  %d/%d", sP4QolPick.made, sP4QolPick.need);
    frFontDrawText(46, 114, 0.0f, 0xffffffffu, 5, 1, text, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0);
    if (sP4QolPick.full > 0) {
        sP4QolPick.full--;
        frFontDrawText(24, 150, 0.0f, 0xffffffffu, 6, 1, "No free place.", FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0);
        frFontDrawText(24, 174, 0.0f, 0xffffffffu, 6, 1, "Unmark one first.", FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0);
    } else {
        nmHelpMessageDraw(24, 150, 0.0f, 0xffffffffu, 1, 6, NM_HELP_SKILL, P4QOL_PICK_ID(sP4QolPick.cursor));
    }
    /* the list: the rows of the Velvet Room's own list (Talk), its cursor and its scroll bar */
    for (row = 0; row < P4QOL_PICK_ROWS && sP4QolPick.top + row < sP4QolPick.count; row++) {
        const s32 index = sP4QolPick.top + row;
        const u16 skill = P4QOL_PICK_ID(index);
        const s32 selected = index == sP4QolPick.cursor;
        const s32 x = 252;
        const s32 y = 27 + row * 29;
        const s32 marked = p4qolSkillPicked(skill) >= 0;

        fclDrawPackSprite(x, y, 0.0f, 255, 0x58, selected);
        fclDrawPackSprite(x, y, 0.0f, 255, 0x59, selected);
        if (selected) {
            fclDrawPackSprite(x, y, 0.0f, 255, 0x5d, 0);
            fclDrawPackSprite(x, y, 0.0f, 255, 0x5e, 0);
        }
        if (marked) {
            campD8DrawSprite(NULL, gCampResources[CAMP_RES_MAIN05], 0x19, (f32)(x + 62), (f32)(y + 101), 0, 0.0f);
        }
        sprintf(text, "%s", gSkillNameTable[skill]);
        frFontDrawText(x + 0x40, y + 0x57, 0.0f, marked ? 0x77ffcfffu : 0xffffffffu, selected ? 5 : 6, 1, text,
                       FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0);
    }
    if (sP4QolPick.count > P4QOL_PICK_ROWS) {
        /* the bar is drawn from y 84 to 274 (190) with a knob of 66; squeezed to the list's 139 */
        const f32 squeeze = 139.0f / 190.0f;
        const s32 knob = sP4QolPick.top * (139 - 48) / (sP4QolPick.count - P4QOL_PICK_ROWS);

        fclDrawPackSpriteEx(256, (s32)(110.0f - 84.0f * squeeze), 0.0f, 255, 0x5a, 0, 0, 0, 0.0f, 1.0f, squeeze);
        fclDrawPackSpriteEx(256, (s32)(110.0f - 84.0f * squeeze), 0.0f, 255, 0x5b, 0, 0, 0, 0.0f, 1.0f, squeeze);
        fclDrawPackSpriteEx(630, 110 + knob, 0.0f, 255, 0x5c, 0, 0, 0, 0.0f, 1.0f, squeeze);
    }
}
