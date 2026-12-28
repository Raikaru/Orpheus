/* "Everyone's gear" (include/p4pc/qol_equip_game.inc): the state and what h_camp.c's own code asks before the definitions.
 * Pasted near the top of the camp unit by tools/gen_port.py. */
#include "p4pc/qol.h"

/* named: the 64-bit build looks up the original compiler's layout of a pasted struct by its name */
static struct P4QolEquipState
{
    u32 camp;       /* this run of the camp's Equip is the extra's */
    u32 list;       /* the status window's member list is the extra's: the hero first, equipment can be changed */
    KwlnTask* campPanel;
    KwlnTask* campKani;
    void* heroPage; /* the hero's member page (The Journey has no member page art for him) and the archive with his picture */
    HCdvd* heroArt;
} sP4QolEquip;

static void p4qolEquipLatch(KwlnTask* menuTask);
static KwlnTask* p4qolEquipOpen(KwlnTask* parent);
static void p4qolEquipClosed(void);
static u32 p4qolEquipMayChange(u32 commandFlags, s32 pcId);
static s32 p4qolEquipMembers(s16* members, s32 count);
static void p4qolEquipListClosed(void);
static const char* p4qolEquipPagePath(void* page, s32 pcId, const char* path);
static u32 p4qolEquipPageLoaded(const void* page);
static u32 p4qolEquipHeroPage(const void* page);
static void p4qolEquipPageGone(const void* page);
static void p4qolEquipDrawPrompts(MaestroRenderNode* parent, const GsTransition* record);
static u32 p4qolEquipHeroBackdrop(s32 pcId);
static u32 p4qolEquipShade(u32 color);
static void p4qolEquipDrawHero(MaestroBlobNode* art, const GsTransition* record);
static void p4qolEquipBanner(KwlnTask* task, u32 commandFlags, u32 visible);
static void p4qolEquipHeroEquip(s16 pcId, s16 category, s16 index);
