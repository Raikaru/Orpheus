/* "Everyone's gear" on a floor: closing the camp gives a friend who is with you, and whose weapon or outfit was changed, a new figure,
 * the way changing it by talking to him does (K_Cmd_END_STATUS_CHECK); the camp waits for it as it waits for the hero's, with the game's
 * NOW LOADING icon while it takes. Pasted into the field event unit by tools/gen_port.py. */
#include "p4pc/qol.h"

extern KwlnTask* nowLoadingCreateTask(void);
extern void nowLoadingRequestFadeOut(KwlnTask* task);

/* Plain variables, not one struct: the 64-bit build checks a struct of game code against the original compiler's layout, and that compiler never sees this pasted file. */
static s32 sP4QolFloorPcId[4];
static u32 sP4QolFloorWeaponType[4];
static u32 sP4QolFloorWeapon[4];
static u32 sP4QolFloorArmor[4];
static u32 sP4QolFloorOn;     /* the switch as the camp opened */
static u32 sP4QolFloorReload; /* bit per slot: the figure being loaded */
static KwlnTask* sP4QolFloorIcon;

static void p4qolEquipFloorLook(s32 pcId, u32* weaponType, u32* weapon, u32* armor, DatUnit* unit)
{
    *weaponType = datCalcGetHeldWeaponType(unit) & 0xff;
    *weapon = datGetEquipmentId(pcId, datGetEquipmentIdx(pcId, EQUIPMENT_TYPE_WEAPON)) & 0xffff;
    *armor = datGetEquipmentId(pcId, datGetEquipmentIdx(pcId, EQUIPMENT_TYPE_ARMOR)) & 0xffff;
}

/* A friend stands in this slot. Not K_FldUnit_IsPcActive: the field releases the party's scene objects before it opens the camp
 * (FLDEVENT_TYPE_CAMP_OPEN, K_FldUnit_ReleasePcSceneRes(1)) and gives them back after it; the figures stay. */
static u32 p4qolEquipFloorThere(s32 slot)
{
    return gFldUnitsPc[slot].genusBase != NULL && gFldUnitsPc[slot].genusBase->unit != NULL && gFldUnitsPc[slot].mdl != NULL;
}

/* Looked at whatever the switch says (reads only): it can be turned on, or off, in the camp's own CONFIG before the camp closes. */
static void p4qolEquipFloorRemember(void)
{
    s32 slot;

    sP4QolFloorOn = p4qol_on(P4QOL_EQUIP_ALL);
    sP4QolFloorReload = 0;
    for (slot = 1; slot < 4; slot++) {
        sP4QolFloorPcId[slot] = 0;
        if (p4qolEquipFloorThere(slot)) {
            sP4QolFloorPcId[slot] = gFldUnitsPc[slot].charId;
            p4qolEquipFloorLook(gFldUnitsPc[slot].charId, &sP4QolFloorWeaponType[slot], &sP4QolFloorWeapon[slot],
                                &sP4QolFloorArmor[slot], gFldUnitsPc[slot].genusBase->unit);
        }
    }
}

static void p4qolEquipFloorReload(void)
{
    s32 slot;
    s32 hand;

    if (!sP4QolFloorOn && !p4qol_on(P4QOL_EQUIP_ALL)) {
        return; /* off the whole time: the game's own camp */
    }
    for (slot = 1; slot < 4; slot++) {
        const s32 pcId = sP4QolFloorPcId[slot];
        u32 weaponType;
        u32 weapon;
        u32 armor;

        if (pcId == 0 || !p4qolEquipFloorThere(slot) || gFldUnitsPc[slot].charId != pcId) {
            continue;
        }
        p4qolEquipFloorLook(pcId, &weaponType, &weapon, &armor, gFldUnitsPc[slot].genusBase->unit);
        if (weaponType != sP4QolFloorWeaponType[slot] || armor != sP4QolFloorArmor[slot]) {
            K_FldUnit_DestroyPcMdl(slot);
            func_004c43b0();
            gFldUnitsPc[slot].mdl = K_FldUnit_LoadPcModel(pcId);
        } else if (weapon != sP4QolFloorWeapon[slot]) {
            for (hand = 0; hand < 5; hand++) {
                mdlDestroyAttachedWpn(gFldUnitsPc[slot].mdl, hand);
            }
            func_004c43b0();
            mdlFileAttachBtlCharWeapons(gFldUnitsPc[slot].mdl);
        } else {
            continue;
        }
        sP4QolFloorReload |= 1u << slot;
        printf("p4qol: equip_all: new figure for %d (slot %d)\n", pcId, slot);
    }
    if (sP4QolFloorReload != 0) {
        sP4QolFloorIcon = nowLoadingCreateTask();
    }
}

/* 1 once every figure asked for is read, weapons too. */
static u32 p4qolEquipFloorReady(void)
{
    s32 slot;
    s32 hand;

    if (sP4QolFloorReload == 0) {
        return 1;
    }
    for (slot = 1; slot < 4; slot++) {
        if ((sP4QolFloorReload & (1u << slot)) == 0) {
            continue;
        }
        if (mdlStreamRead(gFldUnitsPc[slot].mdl) == 0) {
            return 0;
        }
        for (hand = 0; hand < 5; hand++) {
            if (mdlPollAttachedWpnReady(gFldUnitsPc[slot].mdl, hand) == 0) {
                return 0;
            }
        }
    }
    sP4QolFloorReload = 0;
    if (sP4QolFloorIcon != NULL) {
        nowLoadingRequestFadeOut(sP4QolFloorIcon);
        sP4QolFloorIcon = NULL;
    }
    printf("p4qol: equip_all: figures ready\n");
    return 1;
}
