/* "Everyone's gear" (the extra equip_all): the camp's Equip opens the game's own "Check everyone's status" window, the hero first, then
 * everyone who belongs to the party, with you or not. There, and from Fuuka, equipment can be changed; Fuuka's page is to look at.
 * The swap, who can wear what and the "given by the player" mark are the window's own code; the hero is changed the way his own
 * equipment page does it. With the switch off nothing here runs. (A *_game.inc file is pasted into the mirror unit by
 * tools/gen_port.py, so that the 64-bit builds rewrite its guest pointers like the unit's own.) */

static void p4qolEquipLatch(KwlnTask* menuTask)
{
    sP4QolEquip.camp = p4qol_on(P4QOL_EQUIP_ALL) != 0;
    if (sP4QolEquip.camp) {
        h_campRequestRootMenuTransition(menuTask, CAMP_PAGE_CLOSE); /* the window stands over the field, as when Fuuka opens it */
    }
}

/* The window, as script command 309 (Fuuka's "Check everyone's status") opens it, inside the camp. It makes its own name box and Persona
 * card, so the camp's are kept aside until it has closed. */
static KwlnTask* p4qolEquipOpen(KwlnTask* parent)
{
    CampScriptTaskWork* work;
    KwlnTask* task;

    work = (CampScriptTaskWork*)RwCalloc(1, sizeof(CampScriptTaskWork), 0x40000);
    if (work == NULL) {
        return NULL;
    }
    sP4QolEquip.campPanel = sCampPanelTransitionTask;
    sP4QolEquip.campKani = sCampKaniControlTask;
    task = kwlnTaskCreate(parent, "H_FRStatusDisp", KWLN_PRIO_FR_STATUS_DISP, h_campFrStatusUpdateFrStatusDispTask,
                          h_campFrStatusDestroyFrStatusDispTask, work);
    if (task != NULL) {
        work->mode = 1;
    }
    printf("p4qol: equip_all: opened from the camp\n");
    return task;
}

static void p4qolEquipClosed(void)
{
    if (!sP4QolEquip.camp) {
        return;
    }
    sCampPanelTransitionTask = sP4QolEquip.campPanel;
    sCampKaniControlTask = sP4QolEquip.campKani;
    datSetFlag(FLG_HIDE_DATE_HUD, 1); /* the window shows the date again when it closes; the camp does not */
    sP4QolEquip.camp = 0;
}

/* Cross changes equipment on this page: the game's own single-member window, or a page of the extra's list (never Fuuka's). */
static u32 p4qolEquipMayChange(u32 commandFlags, s32 pcId)
{
    return commandFlags == 0 || (sP4QolEquip.list && pcId != PC_FUUKA);
}

/* The window's member list: `members` is what Fuuka's list has (`count` entries). With the switch on it becomes the hero, then everyone
 * who belongs to the party: the game's equipment shop list (fclShopFillEquipmentMemberList) and whoever Fuuka lists, with its rules for
 * Shinjiro and Mitsuru, then Fuuka. */
static s32 p4qolEquipMembers(s16* members, s32 count)
{
    static const s16 order[] = {PC_YUKARI, PC_AIGIS, PC_MITSURU, PC_JUNPEI, PC_AKIHIKO, PC_KEN, PC_SHINJIRO_OR_METIS, PC_KOROMARU, PC_FUUKA};
    static const s16 menuFlag[] = {FLG_MENU_MEMBER_YUKARI, FLG_MENU_MEMBER_AIGIS, FLG_MENU_MEMBER_MITSURU, FLG_MENU_MEMBER_JUNPEI,
                                   FLG_MENU_MEMBER_AKIHIKO, FLG_MENU_MEMBER_KEN, FLG_MENU_MEMBER_SHINJIRO_OR_METIS,
                                   FLG_MENU_MEMBER_KOROMARU, FLG_MENU_MEMBER_FUUKA};
    static const s16 checkFlag[] = {FLG_PARTY_CHECK_YUKARI, FLG_PARTY_CHECK_AIGIS, FLG_PARTY_CHECK_MITSURU, FLG_PARTY_CHECK_JUNPEI,
                                    FLG_PARTY_CHECK_AKIHIKO, FLG_PARTY_CHECK_KEN, FLG_PARTY_CHECK_SHINJIRO_OR_METIS,
                                    FLG_PARTY_CHECK_KOROMARU, FLG_PARTY_CHECK_FUUKA};
    u32 menu = 0;
    u32 check = 0;
    s32 i;

    sP4QolEquip.list = p4qol_on(P4QOL_EQUIP_ALL) != 0;
    if (!sP4QolEquip.list) {
        return count;
    }
    count = 0;
    members[count++] = PC_HERO;
    for (i = 0; i < 9; i++) {
        const s16 pcId = order[i];
        u32 belongs;

        menu |= (datGetFlag(menuFlag[i]) != 0) << i;
        check |= (datGetFlag(checkFlag[i]) != 0) << i;
        belongs = ((menu | check) >> i) & 1;
        if (pcId == PC_SHINJIRO_OR_METIS && datGetFlag(FLG_SHINJIRO_DEAD) != 0) {
            belongs = 0;
        }
        if (pcId == PC_MITSURU && !((check >> i) & 1) && datGetFlag(FLG_SHOP_MITSURU_AVAILABLE) == 0) {
            belongs = 0;
        }
        if (pcId == PC_AIGIS && datGetScenarioMode() != 0) {
            belongs = 0; /* The Answer: she is the hero */
        }
        if (belongs) {
            members[count++] = pcId;
        }
    }
    printf("p4qol: equip_all: party flags %03x, Fuuka's %03x, listed", menu, check);
    for (i = 0; i < count; i++) {
        printf(" %d", members[i]);
    }
    printf("\n");
    return count;
}

static void p4qolEquipListClosed(void)
{
    sP4QolEquip.list = 0;
}

/* The archive a member page asks for. The Journey has none for the hero (The Answer's window has Aigis' own): his picture and backdrop
 * are in the camp's camp_all.pak, the list art in camp_equip.pak. */
static const char* p4qolEquipPagePath(void* page, s32 pcId, const char* path)
{
    if (!sP4QolEquip.list || pcId != PC_HERO || datGetScenarioMode() != 0) {
        return path;
    }
    sP4QolEquip.heroPage = page;
    if (sP4QolEquip.heroArt == NULL) { /* one request for one release, also while a page that slid out is still going */
        sP4QolEquip.heroArt = H_Cdvd_Request("camp/camp_all.pak", HCDVD_FILEARCHIVE);
    }
    return "camp/camp_equip.pak";
}

static u32 p4qolEquipPageLoaded(const void* page)
{
    return page != sP4QolEquip.heroPage || H_Cdvd_IsFileLoaded(sP4QolEquip.heroArt) != 0;
}

static u32 p4qolEquipHeroPage(const void* page)
{
    return page == sP4QolEquip.heroPage;
}

static void p4qolEquipPageGone(const void* page)
{
    if (page == sP4QolEquip.heroPage) {
        H_Cdvd_Destroy(sP4QolEquip.heroArt);
        sP4QolEquip.heroArt = NULL;
        sP4QolEquip.heroPage = NULL;
    }
}

/* The list's hero page, in The Journey (his, made above) and The Answer (Aigis', the window's own). The hero's backdrop is the camp's
 * bright blue shape: tinted to the friends' dark blue (their pictures are 1,40,64; the hero's is 14,139,236). */
static u32 p4qolEquipHeroBackdrop(s32 pcId)
{
    return sP4QolEquip.list && pcId == PC_HERO;
}

static u32 p4qolEquipShade(u32 color)
{
    return 0x12494500u | (color & 0xffu);
}

/* The Journey's hero page: camp_all.pak's art is the camp's, not a member page's, so it is made to look like one. His picture stands where theirs do, a little smaller and further right, so the Hit column stays readable (the pack's frame 0 is the one
 * with a member page's size, 273 x 547). */
static void p4qolEquipDrawHero(MaestroBlobNode* art, const GsTransition* record)
{
    campD8DrawSpriteTintedScaled(NULL, art, 0, record->position.x + 72.0f, record->position.y + 20.0f, 3342, record->fadeAmount,
                                 0xff, 0xff, 0xff, record->depth);
}

/* The prompt bar of a list page on which equipment can be changed: switch member, Persona, change, back (the game's own four). */
static void p4qolEquipDrawPrompts(MaestroRenderNode* parent, const GsTransition* record)
{
    campD8DrawSprite(parent, gCampResources[CAMP_RES_HELP06], 8, 72.0f + record->position.x, record->position.y, record->fadeAmount,
                     record->depth);
    campD8DrawSprite(parent, gCampResources[CAMP_RES_HELP06], 4, 232.0f + record->position.x, record->position.y, record->fadeAmount,
                     record->depth);
    campD8DrawSprite(parent, gCampResources[CAMP_RES_HELP06], 2, 451.0f + record->position.x, record->position.y, record->fadeAmount,
                     record->depth);
    campD8DrawSprite(parent, gCampResources[CAMP_RES_HELP06], 1, 561.0f + record->position.x, record->position.y, record->fadeAmount,
                     record->depth);
}

/* The equipment list hides the window's scrolling banner. The two windows keep that word in different places. */
static void p4qolEquipBanner(KwlnTask* task, u32 commandFlags, u32 visible)
{
    if (commandFlags != 0) {
        ((CampSkillScreenWork*)task->parent->workData)->bannerVisible = visible;
    } else {
        ((CampSkillOuterWork*)task->parent->workData)->scrolling = visible;
    }
}

/* The hero's own equipment page's change: by place in his bag, HP and SP kept as the same share of the new maximum. */
static void p4qolEquipHeroEquip(s16 pcId, s16 category, s16 index)
{
    const s32 oldMaxHp = datGetMaxHp(pcId);
    const s32 oldHp = datGetHp(pcId);
    const s32 oldMaxSp = datGetMaxSp(pcId);
    const s32 oldSp = datGetSp(pcId);

    datSetEquipmentIdx(pcId, category, index);
    if (oldMaxHp != datGetMaxHp(pcId)) {
        datSetHp(pcId, (s16)((oldHp * datGetMaxHp(pcId)) / oldMaxHp));
    }
    if (oldMaxSp != datGetMaxSp(pcId)) {
        datSetSp(pcId, (s16)((oldSp * datGetMaxSp(pcId)) / oldMaxSp));
    }
}
