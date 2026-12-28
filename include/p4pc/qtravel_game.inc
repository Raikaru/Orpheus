/* Quick travel in the game (docs/EXTRAS.md): Square in town, school or dorm opens the list of places, the choice fades out and goes there. Pasted into the field's event unit
 * (config/mirror_fixes.txt), so it sees the game's types; the rules are asked of the field scripts in src/platform/qtravel.c.
 *
 * The list is drawn with the pieces of the camp's item list: its selection bar (camp_item.pak), the camp's OK / Back hints (camp_status.pak), the game's font, and the
 * panel, scroll bar and text colours of that page. */
/* This is game code, so the 64-bit rewriter (tools/port64/gptr_rewrite.py) has to rewrite it: it does that to the mirror's files only, which it knows by the name on the line
 * marker. The line below gives this text such a name (the file does not exist; diagnostics show it). */
#line 9 "src/Kosaka/Field/qtravel_game.inc"
#include "p4pc/qol.h"
#include "p4pc/qtravel.h"
#include "p4pc/qtravel_game.h"
#include "comuTimerSequence.h"
#include "datCalendar.h"
#include "frFont.h"
#include "frFontIds.h"
#include "frTagTable.h"
#include "p4pc/letters.h"
#include "h_maestro.h"
#include "h_cutin.h"
#include "uttmx.h"
#include "Main/admini.h"
#include "Main/datScenario.h"
#include "Script/scrTraceCode.h"
#include "Yajima/y_misc.h"
#include "Yajima/y_stparts.h"
#include "Event/Fcl/fclRound2Ids.h"

/* comuTimerSequence.h also declares the timer's own work, which nothing here touches. The 64-bit build counts each struct of game code whose layout the original compiler never worked out,
 * so ask for this one's size. */
_Static_assert(sizeof(ComuTimerWork) == 88, "ComuTimerWork");

extern u8 datHasSavedEquipment(u32 pcId, s32 slot);
extern s32 Comu_CollectCallLinks(u32* links);
extern const char gFldAreaNames[][0x1A];
extern u16* gFldAreaNameIndexTables[];

extern const char* p4pc_pad_button_label(const char* button); /* src/platform/pad/pad_sdl.c */
extern f32 atan2f(f32 y, f32 x);
extern f32 sqrtf(f32 x);

#define QTG_ROWS 8
#define QTG_PITCH 26
#define QTG_X 22.0f /* the left half, clear of the date at the top right and of the area's name at the bottom left; the item list's measures: the bar from x + 2 to x + 326, the scroll bar at x + 331 */
#define QTG_Y 96.0f

/* A trip to a door: the field it is in and the row of its hit table, until that field has placed the party. */
static struct
{
    s32 pending;
    u16 major, minor, hit;
    ResrcVecParam at; /* the party's arrival point there: the party units point at it */
} sQtgDoor;

enum
{
    QTG_LOAD,
    QTG_WAIT,
    QTG_OPEN,
    QTG_FADE,
    QTG_GONE,
    QTG_CLOSING
};

/* What the one window lists. Its keys: Square opens the rooms here; Start the shops and facilities here; Select the map, where an area is chosen and then a room (or a shop) in it. */
enum
{
    QTG_VIEW_ROOMS,
    QTG_VIEW_SHOPS,
    QTG_VIEW_MAP,
    QTG_VIEW_FAR_ROOMS,
    QTG_VIEW_FAR_SHOPS,
    QTG_VIEWS
};

typedef struct QtgWork
{
    s32 state, frames, view;
    HCdvd* itemPak;
    HCdvd* helpPak;
    MaestroBlobNode* item;
    MaestroBlobNode* help;
    s32 cursor[QTG_VIEWS], top[QTG_VIEWS];
    s32 count;            /* rows of the list shown */
    u8 row[QT_SPOTS];     /* each row's place in sQtgHere or sQtgFar */
    s32 hereArea, farArea; /* -1: none */
} QtgWork;

/* The one window's lists. They are the port's own structs, which hold host pointers, so they are kept out of QtgWork: the 64-bit build checks that a struct of game code
 * lays out as on the console. p4qtravel_press clears them. */
static QtAreas sQtgAreas;
static QtSpots sQtgHere, sQtgFar; /* the area one stands in; the area chosen on the map */
static QtPlace sQtgTrip;

/* ---- what the scripts may ask: reads only ---- */

static int qtgFlag(void* ctx, int id)
{
    return datIsFlagSet(id) != 0;
}
static int qtgMonth(void* ctx)
{
    return clndGetCurrentMonth();
}
static int qtgDay(void* ctx)
{
    return clndGetCurrentDay();
}
static int qtgWeekDay(void* ctx)
{
    return (int)clndGetCurrentWeekDay();
}
static int qtgTime(void* ctx)
{
    return datGetTime();
}
static int qtgDateInRange(void* ctx, int startMonth, int startDay, int endMonth, int endDay)
{
    return clndIsDateInRange(startMonth, startDay, endMonth, endDay) == 1;
}
static int qtgPartyId(void* ctx, int slot)
{
    return slot >= 0 && slot < 4 ? gGlobalWork.partyIds[slot] : 0;
}
static int qtgHp(void* ctx, int member)
{
    return member >= 1 && member <= 10 ? datGetHp(member) : 0;
}
static int qtgFollowerInBattle(void* ctx, int follower)
{
    return follower >= 0 && follower < 3 ? Y_Misc_IsFollowerInSoloBattle((char)(follower + 1)) != 0 : 0;
}
static int qtgGlobal(void* ctx, int index)
{
    return index >= 0 && index < 256 ? gScrMemory->i[index] : 0;
}

static int qtgOther(void* ctx, int command, int arg)
{
    s32 slot, i, count = 0;
    u32 links[64];

    switch (command)
    {
    case 201:
        return arg >= 1 && arg <= 10 ? datGetPhysicalCondition((s16)arg) : 0;
    case 331:
        return datFindDueDayEvent(&slot) == 1;
    case 218:
        return arg >= 0 && arg < 30 ? datGetSocialLinkLevel((s16)arg) : 0;
    case 370:
        return Comu_CollectCallLinks(links) != 0; /* the phone call a holiday morning may bring */
    case 464: /* K_Cmd_COUNT_ARAGAKI_EQUIPMENT */
        for (i = 0; i < 4; i++)
        {
            count += datHasSavedEquipment(PC_SHINJIRO_OR_METIS, i) != NULL;
        }
        for (i = 0; i < 4; i++)
        {
            count += datIsPartyEquipmentPlayerSupplied(PC_SHINJIRO_OR_METIS, datGetEquipmentIdx(PC_SHINJIRO_OR_METIS, (s16)i)) != 0;
        }
        return count;
    default:
        return 0;
    }
}

static void* qtgRead(void* ctx, const char* path, size_t* size)
{
    HCdvd* request;
    void* copy;

    if (H_Cdvd_FileExists(path) == 0)
    {
        return NULL;
    }
    request = H_Cdvd_Request(path, HCDVD_FILENORMAL);
    if (request == NULL)
    {
        return NULL;
    }
    H_Cdvd_ReadSync(request);
    copy = qt_copy(request->request.fileMemory, request->request.fileSize);
    if (copy != NULL)
    {
        *size = request->request.fileSize;
    }
    H_Cdvd_Destroy(request);
    return copy;
}
static void qtgRelease(void* ctx, void* data)
{
    qt_free(data);
}
static const char* qtgFieldName(void* ctx, int major, int minor)
{
    u16* table = major >= 0 && major < 16 ? gFldAreaNameIndexTables[major] : NULL;

    return table != NULL && minor > 0 && minor < 32 ? gFldAreaNames[table[minor]] : NULL;
}
static const char* qtgName(void* ctx, int index)
{
    return index > 0 && index < 120 ? gFldAreaNames[index] : NULL;
}

/* as arguments: see qt_game_init in p4pc/qtravel.h */
static void qtgGame(QtGame* game)
{
    qt_game_init(game, datGetScenarioMode() != 0, qtgFlag, qtgMonth, qtgDay, qtgWeekDay, qtgTime, qtgDateInRange, qtgPartyId, qtgHp, qtgFollowerInBattle, qtgGlobal, qtgOther, qtgRead,
                 qtgRelease, qtgFieldName, qtgName);
}

/* ---- the window ---- */

/* The title in the CONFIG page's heavy capitals (include/p4pc/letters.h), its top left corner at x, y, `most` wide at most. 0: the disc lacks a letter of it. */
static s32 qtgHeavy(const char* text, f32 x, f32 y, f32 height, u32 rgb, f32 most)
{
    static const s32 order[4] = {0, 1, 3, 2};
    const f32 scale = height / P4LETTERS_HEIGHT;
    const f32 width = p4letters_width(text) * scale;
    const f32 squeeze = width > most ? most / width : 1.0f;
    const f32 recipZ = 1.0f / kwlnGetMainCamera()->nearPlane;
    const f32 z = RwIm2DGetNearScreenZ();
    RwIm2DVertex v[4];
    P4Letter letter;
    f32 pen = (f32)(s32)(x + 0.5f);
    s32 i;

    if (width < 0.0f)
    {
        return 0;
    }
    for (; *text != '\0'; text++)
    {
        f32 w, h;

        if (*text == ' ')
        {
            pen += P4LETTERS_SPACE * scale * squeeze;
            continue;
        }
        if (!p4letters_get((u8)*text, &letter))
        {
            continue;
        }
        w = letter.w * scale * squeeze;
        h = letter.h * scale;
        for (i = 0; i < 4; i++)
        {
            const s32 right = order[i] == 1 || order[i] == 2;
            const s32 below = order[i] >= 2;

            v[i].u.els.scrVertex.x = pen + (right ? w : 0.0f);
            v[i].u.els.scrVertex.y = y + (below ? h : 0.0f);
            v[i].u.els.scrVertex.z = z;
            v[i].u.els.recipZ = recipZ;
            v[i].u.els.u = right ? letter.u1 : letter.u0;
            v[i].u.els.v = below ? letter.v1 : letter.v0;
            v[i].u.els.color.r = (f32)((rgb >> 24) & 0xff);
            v[i].u.els.color.g = (f32)((rgb >> 16) & 0xff);
            v[i].u.els.color.b = (f32)((rgb >> 8) & 0xff);
            v[i].u.els.color.a = 255.0f;
        }
        /* the states of the game's own 2D pictures, as the CONFIG page sets them for these letters (overrides/00155830.c) */
        RwRenderStateSet((RwRenderState)6, (void*)1);
        RwRenderStateSet((RwRenderState)7, (void*)2);
        RwRenderStateSet((RwRenderState)8, (void*)1);
        RwRenderStateSet((RwRenderState)9, (void*)2);
        RwRenderStateSet((RwRenderState)0xc, (void*)1);
        RwRenderStateSet((RwRenderState)0xb, (void*)6);
        RwRenderStateSet((RwRenderState)0xa, (void*)5);
        RwRenderStateSet((RwRenderState)2, (void*)3);
        RpSkyRenderStateSet((RpSkyRenderState)2, (void*)0x44);
        RpSkyRenderStateSet((RpSkyRenderState)3, (void*)0x717fb);
        RwRenderStateSet((RwRenderState)1, P4_G2H(letter.raster));
        RwIm2DRenderPrimitive(rwPRIMTYPETRISTRIP, v, 4);
        pen += letter.advance * scale * squeeze;
    }
    return 1;
}

/* A title: the heavy capitals, else the bold font in capitals, taller, drawn three times a pixel apart (it draws a faint mark for a space, so a word at a time). */
static void qtgTitle(const char* text, f32 x, f32 y)
{
    char word[40];
    s32 drawX = (s32)x;
    s32 n = 0, i;

    if (qtgHeavy(text, x, y - 11.0f, 22.0f, 0x01284000u, 326.0f))
    {
        return;
    }
    for (;; text++)
    {
        if (*text != ' ' && *text != '\0' && n < 39)
        {
            word[n++] = (*text >= 'a' && *text <= 'z') ? *text - 32 : *text;
            continue;
        }
        word[n] = '\0';
        if (n > 0)
        {
            s32 width;

            gFrFontHeightScale = 156;
            width = frFontDrawTextWidthScaled(-3000, (s32)y, 0.0f, 0x012840ffu, 6, 0, word, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT | 1, 116);
            for (i = 0; i < 3; i++)
            {
                gFrFontHeightScale = 156;
                frFontDrawTextWidthScaled(drawX + i, (s32)y, 0.0f, 0x012840ffu, 6, 0, word, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 116);
            }
            gFrFontHeightScale = 0;
            drawX += width + 12;
        }
        n = 0;
        if (*text == '\0')
        {
            return;
        }
    }
}

static void qtgRowText(const char* text, s32 row, s32 selected, f32 x)
{
    /* the item list's own text: font 1, palette 6 on the bar, 10 on the panel */
    frFontDrawTextWidthScaled((s32)x, (s32)(QTG_Y + 13.0f + (f32)(row * QTG_PITCH)), 0.0f, 0xffffffffu, selected ? 6 : 10, 1, text, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0x78);
}

/* A hint: a button's name in a dark box as the game draws its L1 / R1, then what it does. Returns where the next one may start. */
static f32 qtgHint(const char* button, const char* what, f32 x, f32 y)
{
    s32 width = frFontDrawTextWidthScaled(-3000, (s32)y, 0.0f, 0xffffffffu, 6, 1, button, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT | 1, 0x58);

    H_Maestro_DrawFilledRect(0.0f, 0x012840ffu, x, y - 2.0f, width + 10, 20);
    frFontDrawTextWidthScaled((s32)x + 5, (s32)y, 0.0f, 0xffffffffu, 6, 1, button, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0x58);
    x += (f32)(width + 16);
    width = frFontDrawTextWidthScaled(-3000, (s32)y, 0.0f, 0xffffffffu, 10, 1, what, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT | 1, 0x64);
    frFontDrawTextWidthScaled((s32)x, (s32)y, 0.0f, 0xffffffffu, 10, 1, what, FRFONT_ALIGN_UP_30_PERCENT_HEIGHT, 0x64);
    return x + (f32)(width + 18);
}

/* The list of the current view. */
static const QtSpots* qtgSpots(const QtgWork* work)
{
    return work->view == QTG_VIEW_FAR_ROOMS || work->view == QTG_VIEW_FAR_SHOPS ? &sQtgFar : &sQtgHere;
}

static void qtgShow(QtgWork* work, s32 view)
{
    const s32 shops = view == QTG_VIEW_SHOPS || view == QTG_VIEW_FAR_SHOPS;
    s32 i;

    work->view = view;
    work->count = 0;
    if (view == QTG_VIEW_MAP)
    {
        work->count = sQtgAreas.count;
    }
    else
    {
        const QtSpots* spots = qtgSpots(work);

        for (i = 0; i < spots->count; i++)
        {
            if (spots->spot[i].shop == shops)
            {
                work->row[work->count++] = (u8)i;
            }
        }
    }
    if (work->cursor[view] >= work->count)
    {
        work->cursor[view] = 0;
        work->top[view] = 0;
    }
    /* for the log of a test run: the list as it is shown */
    for (i = 0; i < work->count; i++)
    {
        qt_log("list %d [%d] %s", view, i, view == QTG_VIEW_MAP ? sQtgAreas.area[i].name : qtgSpots(work)->spot[work->row[i]].name);
    }
}

static void qtgTopBar(QtgWork* work)
{
    const char* title = "QUICK TRAVEL";

    if (work->view == QTG_VIEW_MAP)
    {
        title = "MAP";
    }
    else if (work->view == QTG_VIEW_SHOPS || work->view == QTG_VIEW_FAR_SHOPS)
    {
        title = "SHOPS";
    }
    else if (work->view == QTG_VIEW_FAR_ROOMS && work->farArea >= 0)
    {
        title = sQtgAreas.area[work->farArea].name;
    }
    qtgTitle(title, QTG_X + 6.0f, QTG_Y - 24.0f);
}

static void qtgDraw(QtgWork* work)
{
    void* parent = NULL;
    const s32 cursor = work->cursor[work->view], top = work->top[work->view];
    const s32 height = 46 + QTG_ROWS * QTG_PITCH + 72;
    const f32 foot = QTG_Y + QTG_ROWS * QTG_PITCH + 14.0f;
    s32 row;

    /* the panel: the item page's light blue, its darker edge on the left */
    H_Maestro_DrawFilledRect(0.0f, 0x4da3ffffu, QTG_X - 14.0f, QTG_Y - 46.0f, 362, height);
    H_Maestro_DrawFilledRect(0.0f, 0x0d89ebffu, QTG_X - 22.0f, QTG_Y - 46.0f, 8, height);
    qtgTopBar(work);

    if (work->count == 0)
    {
        qtgRowText(work->view == QTG_VIEW_SHOPS || work->view == QTG_VIEW_FAR_SHOPS ? "No shops to go to." : "No rooms to go to.", 0, 0, QTG_X + 24.0f);
    }
    else
    {
        const f32 barY = QTG_Y + 6.0f + (f32)((cursor - top) * QTG_PITCH);

        campD8DrawSprite(parent, work->item, 0x17, QTG_X + 2.0f, barY, 0, 0.0f);
        campD8DrawSprite(parent, work->item, 0x16, QTG_X + 317.0f, barY, 0, 0.0f);
    }
    for (row = 0; row < QTG_ROWS && top + row < work->count; row++)
    {
        const s32 i = top + row;

        if (work->view == QTG_VIEW_MAP)
        {
            qtgRowText(sQtgAreas.area[i].name, row, i == cursor, QTG_X + 24.0f);
            if (sQtgAreas.area[i].here)
            {
                qtgRowText("here", row, i == cursor, QTG_X + 272.0f);
            }
        }
        else
        {
            qtgRowText(qtgSpots(work)->spot[work->row[i]].name, row, i == cursor, QTG_X + 24.0f);
        }
    }
    if (work->count > QTG_ROWS)
    {
        const s32 track = QTG_ROWS * QTG_PITCH;
        const s32 thumb = track * QTG_ROWS / work->count;

        H_Maestro_DrawFilledRect(0.0f, 0x012840ffu, QTG_X + 333.0f, QTG_Y + 6.0f, 4, track);
        H_Maestro_DrawFilledRect(0.0f, 0x4fa4fdffu, QTG_X + 332.0f, QTG_Y + 6.0f + (f32)((track - thumb) * top / (work->count - QTG_ROWS)), 6, thumb);
    }
    /* the keys */
    {
        const s32 shops = work->view == QTG_VIEW_SHOPS || work->view == QTG_VIEW_FAR_SHOPS;
        const f32 next = qtgHint(p4pc_pad_button_label("start"), shops ? "Rooms" : "Shops", QTG_X + 6.0f, foot + 8.0f);

        if (work->view != QTG_VIEW_MAP)
        {
            qtgHint(p4pc_pad_button_label("select"), "Map", next, foot + 8.0f);
        }
        if (work->count > QTG_ROWS)
        {
            qtgHint("Left/Right", "Page", QTG_X + 6.0f, foot + 36.0f);
        }
    }
    if (work->count > 0)
    {
        campD8DrawSprite(parent, work->help, 0, QTG_X + 196.0f, foot + 24.0f, 0, 0.0f);
    }
    campD8DrawSprite(parent, work->help, 1, QTG_X + 262.0f, foot + 24.0f, 0, 0.0f);
}

/* ---- the task ---- */

static s32 qtgPressed(u16 buttons, s32 repeat)
{
    return repeat ? ((gPads[HPAD_PORT_1].btn.justPressedRepeat | gPads[HPAD_PORT_1].virtualBtn.justPressedRepeat) & buttons) != 0
                  : ((gPads[HPAD_PORT_1].btn.justPressed | gPads[HPAD_PORT_1].virtualBtn.justPressed) & buttons) != 0;
}

static void qtgSound(s32 sound)
{
    H_Snd_PlaySeCue(HSND_BANK_COMMON_SE, 0, 0, sound);
}

/* Up and down go round; left and right go a page, to the ends at the last one. */
static void qtgMove(QtgWork* work)
{
    s32* cursor = &work->cursor[work->view];
    s32* top = &work->top[work->view];
    const s32 step = qtgPressed(HPAD_BTN_UP, 1) ? -1 : qtgPressed(HPAD_BTN_DOWN, 1) ? 1 : 0;
    const s32 page = qtgPressed(HPAD_BTN_LEFT, 1) ? -QTG_ROWS : qtgPressed(HPAD_BTN_RIGHT, 1) ? QTG_ROWS : 0;
    s32 next = *cursor;

    if (work->count <= 1 || (step == 0 && page == 0))
    {
        return;
    }
    if (step != 0)
    {
        next = (next + work->count + step) % work->count;
    }
    else
    {
        next += page;
        next = next < 0 ? 0 : next >= work->count ? work->count - 1 : next;
    }
    if (next == *cursor)
    {
        return;
    }
    *cursor = next;
    if (next < *top)
    {
        *top = next;
    }
    if (next >= *top + QTG_ROWS)
    {
        *top = next - QTG_ROWS + 1;
    }
    qtgSound(step != 0 ? NMUI_SOUND_CURSOR : NMUI_SOUND_PAGE);
}

/* An area chosen on the map: its rooms (where the town map puts you first) and its shops. */
static void qtgChooseArea(QtgWork* work, s32 area)
{
    QtGame game;

    if (area == work->hereArea)
    {
        qtgShow(work, QTG_VIEW_ROOMS);
        return;
    }
    if (area != work->farArea)
    {
        qtgGame(&game);
        qt_spots(&game, gMtScene->fldMajorId, gMtScene->fldMinorId, &sQtgAreas.area[area], &sQtgFar);
        work->farArea = area;
        work->cursor[QTG_VIEW_FAR_ROOMS] = 0;
        work->top[QTG_VIEW_FAR_ROOMS] = 0;
        work->cursor[QTG_VIEW_FAR_SHOPS] = 0;
        work->top[QTG_VIEW_FAR_SHOPS] = 0;
    }
    qtgShow(work, QTG_VIEW_FAR_ROOMS);
}

static void qtgKeys(QtgWork* work)
{
    const s32 far = work->view == QTG_VIEW_FAR_ROOMS || work->view == QTG_VIEW_FAR_SHOPS;
    const s32 shops = work->view == QTG_VIEW_SHOPS || work->view == QTG_VIEW_FAR_SHOPS;

    qtgMove(work);
    if (qtgPressed(HPAD_BTN_SQUARE, 0))
    {
        qtgSound(NMUI_SOUND_CANCEL);
        work->state = QTG_CLOSING;
    }
    else if (qtgPressed(HPAD_BTN_CROSS, 0))
    {
        if (work->count == 0)
        {
            return;
        }
        qtgSound(NMUI_SOUND_CONFIRM);
        if (work->view == QTG_VIEW_MAP)
        {
            qtgChooseArea(work, work->cursor[QTG_VIEW_MAP]);
        }
        else
        {
            sQtgTrip = qtgSpots(work)->spot[work->row[work->cursor[work->view]]];
            H_Fade_FadeOut();
            H_Fade_SetType(1); /* the town map's own fade */
            work->state = QTG_FADE;
        }
    }
    else if (qtgPressed(HPAD_BTN_CIRCLE, 0))
    {
        qtgSound(NMUI_SOUND_CANCEL);
        if (far)
        {
            qtgShow(work, QTG_VIEW_MAP);
        }
        else if (work->view != QTG_VIEW_ROOMS)
        {
            qtgShow(work, QTG_VIEW_ROOMS);
        }
        else
        {
            work->state = QTG_CLOSING;
        }
    }
    else if (qtgPressed(HPAD_BTN_START, 0))
    {
        if (work->view == QTG_VIEW_MAP)
        {
            qtgSound(NMUI_SOUND_CONFIRM);
            qtgChooseArea(work, work->cursor[QTG_VIEW_MAP]);
            qtgShow(work, work->view == QTG_VIEW_ROOMS ? QTG_VIEW_SHOPS : QTG_VIEW_FAR_SHOPS);
        }
        else
        {
            qtgSound(NMUI_SOUND_CONFIRM);
            qtgShow(work, shops ? (far ? QTG_VIEW_FAR_ROOMS : QTG_VIEW_ROOMS) : (far ? QTG_VIEW_FAR_SHOPS : QTG_VIEW_SHOPS));
        }
    }
    else if (qtgPressed(HPAD_BTN_SELECT, 0))
    {
        /* the map: only when a way out of here leads to the town map and it offers somewhere else */
        if (sQtgAreas.count <= (work->hereArea >= 0 ? 1 : 0))
        {
            qtgSound(NMUI_SOUND_ERROR);
        }
        else if (work->view != QTG_VIEW_MAP)
        {
            qtgSound(NMUI_SOUND_CONFIRM);
            qtgShow(work, QTG_VIEW_MAP);
        }
    }
}

static void qtgGo(QtgWork* work)
{
    const QtPlace* to = &sQtgTrip;
    ComuFieldSeqReq data;
    s32 i;

    for (i = 0; i < to->nwrites; i++)
    {
        datSetFlag(to->writeFlag[i], to->writeValue[i]);
    }
    sQtgDoor.pending = to->hit >= 0;
    sQtgDoor.major = to->major;
    sQtgDoor.minor = to->minor;
    sQtgDoor.hit = to->hit >= 0 ? to->hit : 0;
    qt_log("to %s (f%03d_%03d entry %d door %d), %d flag writes", to->name, to->major, to->minor, to->entry, to->hit, to->nwrites);
    clndStopActionTask();
    memset(&data, 0, sizeof(data));
    data.majorId = to->major;
    data.minorId = to->minor;
    data.entryId = to->entry;
    data.altMinorId = to->altMinor;
    adminiChangeSeq(ADMINI_SEQ_FIELD, &data, sizeof(data), false);
    K_FldUnit_SuspendThinkTasks();
}

static void qtgFree(QtgWork* work)
{
    if (work->item != NULL)
    {
        campD8FreeSpritePack(work->item);
        work->item = NULL;
    }
    if (work->help != NULL)
    {
        campD8FreeSpritePack(work->help);
        work->help = NULL;
    }
    if (work->itemPak != NULL)
    {
        H_Cdvd_Destroy(work->itemPak);
        work->itemPak = NULL;
    }
    if (work->helpPak != NULL)
    {
        H_Cdvd_Destroy(work->helpPak);
        work->helpPak = NULL;
    }
}

static void* qtgUpdate(KwlnTask* task)
{
    QtgWork* work = task->workData;
    QtGame game;
    u32 size;
    s32 i;

    switch (work->state)
    {
    case QTG_LOAD:
        if (!H_Cdvd_IsFileLoaded(work->itemPak) || !H_Cdvd_IsFileLoaded(work->helpPak))
        {
            break;
        }
        work->item = campD8LoadSpritePackFromMemory(H_Cdvd_ArchiveGetFile(work->itemPak, 0, &size));
        work->help = campD8LoadSpritePackFromMemory(H_Cdvd_ArchiveGetFile(work->helpPak, 7, &size));
        work->state = QTG_WAIT;
        break;
    case QTG_WAIT:
        if (!campD8IsSpritePackLoaded(&work->item->state) || !campD8IsSpritePackLoaded(&work->help->state))
        {
            break;
        }
        qtgGame(&game);
        qt_check(&game, gMtScene->fldMajorId, gMtScene->fldMinorId);
        qt_areas(&game, gMtScene->fldMajorId, gMtScene->fldMinorId, &sQtgAreas);
        work->hereArea = -1;
        work->farArea = -1;
        for (i = 0; i < sQtgAreas.count; i++)
        {
            if (sQtgAreas.area[i].here)
            {
                work->hereArea = i;
                work->cursor[QTG_VIEW_MAP] = i;
            }
        }
        if (work->hereArea >= 0)
        {
            qt_spots(&game, gMtScene->fldMajorId, gMtScene->fldMinorId, &sQtgAreas.area[work->hereArea], &sQtgHere);
        }
        qt_log("%d area(s) from f%03d_%03d, %d place(s) here, %d/%d time %d", sQtgAreas.count, gMtScene->fldMajorId, gMtScene->fldMinorId, sQtgHere.count, (int)clndGetCurrentMonth(),
               (int)clndGetCurrentDay(), (int)datGetTime());
        /* a place with no door of its own to offer (the shrine, the dorm's entrance): the list opens on the map */
        qtgShow(work, sQtgHere.count == 0 && sQtgAreas.count > 0 ? QTG_VIEW_MAP : QTG_VIEW_ROOMS);
        work->state = QTG_OPEN;
        break;
    case QTG_OPEN:
        qtgKeys(work);
        break;
    case QTG_FADE:
        if (H_Fade_IsIdleOrHolding() != 0)
        {
            qtgGo(work);
            work->state = QTG_GONE; /* the field sequence takes this task away with the field */
        }
        break;
    case QTG_CLOSING:
        /* the pictures go one frame after the last one was drawn */
        if (++work->frames >= 3)
        {
            return KWLNTASK_STOP;
        }
        break;
    default:
        break;
    }
    if (work->state == QTG_OPEN)
    {
        qtgDraw(work);
    }
    return KWLNTASK_CONTINUE;
}

static void qtgDestroy(KwlnTask* task)
{
    QtgWork* work = task->workData;

    qtgFree(work);
    RwFree(work);
}

/* The switch, asked before anything else looks at the button: with it off the field's own code runs as it did. */
static s32 p4qtravel_ready(void)
{
    return p4qol_on(P4QOL_QUICK_TRAVEL);
}

/* Square in the field's idle state: 1 when the list opened, and then the field waits for `*taskSlot` as it does for a door's script (FLDEVENT_TYPE_OBJ_INTERACT). */
static s32 p4qtravel_press(KwlnTask** taskSlot)
{
    QtgWork* work;
    KwlnTask* task;

    if (!qt_known(gMtScene->fldMajorId, datGetScenarioMode() != 0) || datGetFlag(FLG_CAMP_MENU_DISABLED) != 0)
    {
        return 0;
    }
    work = RwCalloc(1, sizeof(QtgWork), rwMEMHINTDUR_GLOBAL);
    if (work == NULL)
    {
        return 0;
    }
    memset(&sQtgAreas, 0, sizeof(sQtgAreas));
    memset(&sQtgHere, 0, sizeof(sQtgHere));
    memset(&sQtgFar, 0, sizeof(sQtgFar));
    task = kwlnTaskCreate(K_Field_Get()->rootTask, "p4qtravel", KWLN_PRIO_ETC_DRAW, qtgUpdate, qtgDestroy, work);
    if (task == NULL)
    {
        RwFree(work);
        return 0;
    }
    work->itemPak = H_Cdvd_Request("camp/camp_item.pak", 1);
    work->helpPak = H_Cdvd_Request("camp/camp_status.pak", 1);
    *taskSlot = task;
    qtgSound(NMUI_SOUND_CURSOR);
    K_VPad_SetControlMode(K_Field_Get()->playerPadTask, 1);
    K_Encount_SetPaused(1);
    K_Support_SetPeriodicDisabled(K_Field_Get()->supporterTask, 1);
    K_FldUnit_SetEnemyPopPaused(K_Field_Get()->reaperTask, 1);
    Y_StParts_SetEnemiesPaused(1);
    Y_Misc_SetFollowersPausedExcept(0, 1);
    if (K_Field_Get()->mapTask != NULL)
    {
        Y_Misc_SetSmapDrawVisible(K_Field_Get()->mapTask, 0);
    }
    if (K_Field_Get()->partyPanelTask != NULL)
    {
        h_permixefcSetPartyPanelVisible(K_Field_Get()->partyPanelTask, 0);
    }
    /* the area's name stays at the bottom left: the list is above it */
    Y_StParts_PauseKyotoNpcs();
    return 1;
}

void p4qtravel_arrive(u16 majorId, u16 minorId)
{
    ResrcFldHit* hit;
    ResrcVecParam* marker;
    RwV3d target, stand;
    f32 dx, dz, best = 1.0e12f;
    s32 i;

    if (!sQtgDoor.pending)
    {
        return;
    }
    sQtgDoor.pending = 0;
    if (majorId != sQtgDoor.major || minorId != sQtgDoor.minor || sQtgDoor.hit >= (u32)K_Field_Get()->tableCount)
    {
        return;
    }
    for (hit = (ResrcFldHit*)MT_Scene_GetResListHead(RESRC_TYPE_FLDHIT); hit != NULL; hit = (ResrcFldHit*)hit->base.next)
    {
        if ((hit->base.resTypeId & 0x3ff) == sQtgDoor.hit)
        {
            break;
        }
    }
    if (hit == NULL)
    {
        return;
    }
    /* face the point the door's prompt looks for (FldHitRecord::areaPoint); a door anchored at its centre is faced from the nearest arrival point */
    target = hit->center;
    switch (K_Field_Get()->tableData[sQtgDoor.hit].areaPoint)
    {
    case FLDHIT_AREA_POINT_VERTICES_01:
        target.x = (hit->vertices[0].x + hit->vertices[1].x) / 2.0f;
        target.z = (hit->vertices[0].z + hit->vertices[1].z) / 2.0f;
        break;
    case FLDHIT_AREA_POINT_VERTICES_02:
        target.x = (hit->vertices[0].x + hit->vertices[2].x) / 2.0f;
        target.z = (hit->vertices[0].z + hit->vertices[2].z) / 2.0f;
        break;
    case FLDHIT_AREA_POINT_VERTICES_23:
        target.x = (hit->vertices[2].x + hit->vertices[3].x) / 2.0f;
        target.z = (hit->vertices[2].z + hit->vertices[3].z) / 2.0f;
        break;
    case FLDHIT_AREA_POINT_VERTICES_13:
        target.x = (hit->vertices[1].x + hit->vertices[3].x) / 2.0f;
        target.z = (hit->vertices[1].z + hit->vertices[3].z) / 2.0f;
        break;
    default:
        break;
    }
    dx = target.x - hit->center.x;
    dz = target.z - hit->center.z;
    stand = hit->center;
    if (dx * dx + dz * dz >= 1.0f)
    {
        /* a step off the centre: the two triangles of an area meet on a diagonal through it */
        const f32 length = sqrtf(dx * dx + dz * dz);

        stand.x += dx / length * 2.0f;
        stand.z += dz / length * 2.0f;
    }
    else
    {
        /* the prompt looks for the centre itself: stand a little way off it, on the side of the nearest arrival point (the floor one walks on), still inside the area */
        const f32 ax = hit->vertices[1].x - hit->vertices[0].x, az = hit->vertices[1].z - hit->vertices[0].z;
        const f32 bx = hit->vertices[2].x - hit->vertices[0].x, bz = hit->vertices[2].z - hit->vertices[0].z;
        const f32 sideA = sqrtf(ax * ax + az * az), sideB = sqrtf(bx * bx + bz * bz);
        const f32 away = (sideA < sideB ? sideA : sideB) * 0.25f;

        for (marker = (ResrcVecParam*)MT_Scene_GetResListHead(RESRC_TYPE_14); marker != NULL; marker = (ResrcVecParam*)marker->base.next)
        {
            const f32 mx = marker->vec100.x - hit->center.x, mz = marker->vec100.z - hit->center.z;
            const f32 length = mx * mx + mz * mz;

            if (length < best && length > 1.0f)
            {
                best = length;
                dx = mx;
                dz = mz;
            }
        }
        if (best < 1.0e12f)
        {
            stand.x += dx / sqrtf(best) * away;
            stand.z += dz / sqrtf(best) * away;
        }
    }
    /* face the area point from where the party stands */
    dx = target.x - stand.x;
    dz = target.z - stand.z;
    memset(&sQtgDoor.at, 0, sizeof(sQtgDoor.at));
    sQtgDoor.at.vec100 = stand;
    sQtgDoor.at.value10c = atan2f(dx, dz) * (180.0f / 3.14159265f);
    qt_log("door %d: area point %d, centre %.0f %.0f %.0f, corners %.0f,%.0f,%.0f %.0f,%.0f,%.0f %.0f,%.0f,%.0f %.0f,%.0f,%.0f", sQtgDoor.hit, K_Field_Get()->tableData[sQtgDoor.hit].areaPoint, hit->center.x, hit->center.y, hit->center.z,
           hit->vertices[0].x, hit->vertices[0].y, hit->vertices[0].z, hit->vertices[1].x, hit->vertices[1].y, hit->vertices[1].z, hit->vertices[2].x, hit->vertices[2].y, hit->vertices[2].z, hit->vertices[3].x, hit->vertices[3].y, hit->vertices[3].z);
    for (i = 0; i < FLDUNIT_PC_MAX; i++)
    {
        if (gFldUnitsPc[i].genusBase != NULL)
        {
            gFldUnitsPc[i].placement = &sQtgDoor.at;
        }
    }
    qt_log("at the door, %.0f %.0f %.0f facing %.0f", sQtgDoor.at.vec100.x, sQtgDoor.at.vec100.y, sQtgDoor.at.vec100.z, sQtgDoor.at.value10c);
}
