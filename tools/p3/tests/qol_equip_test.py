#!/usr/bin/env python3
"""Host test of "Everyone's gear" (include/p4pc/qol_equip_game.inc and qol_equip_floor_game.inc), compiled as they stand with small
stand-ins for the game. It checks that:

  1. the member list is the hero, then the game's own equipment shop list (fclShopFillEquipmentMemberList, taken from the decomp as it
     is) together with whoever Fuuka lists, Shinjiro gone once he is dead, no second Aigis in The Answer, Fuuka last;
  2. equipment can be changed on the game's own single-member window, and on a list page of the extra for everyone but Fuuka;
  3. after the camp, exactly the friends whose weapon or outfit changed get a new figure (a full one for another weapon type or armor,
     the weapons only for another weapon of the same type), and the camp waits for it, also when the switch is turned on or off while the
     camp is open; with the switch off from its opening to its closing nothing is done.

    python tools/p3/tests/qol_equip_test.py [--decomp DIR] [--cc gcc]
    python tools/p3/tests/qol_equip_test.py --mutate nodead    must FAIL (Shinjiro listed after his death)
    python tools/p3/tests/qol_equip_test.py --mutate active    must FAIL (the floor asks K_FldUnit_IsPcActive, false while the camp is up)
    python tools/p3/tests/qol_equip_test.py --mutate atopen    must FAIL (the floor remembers only with the switch on as the camp opens)
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

PRELUDE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32;
enum { PC_HERO = 1, PC_YUKARI, PC_AIGIS, PC_MITSURU, PC_JUNPEI, PC_FUUKA, PC_AKIHIKO, PC_KEN, PC_SHINJIRO_OR_METIS, PC_KOROMARU, PC_MAX };
enum { EQUIPMENT_TYPE_WEAPON, EQUIPMENT_TYPE_ARMOR };
#define P4QOL_EQUIP_ALL 0
static int sSwitch, sAnswer;
static u8 sFlag[8192];
static int p4qol_on(int id) { (void)id; return sSwitch; }
static u32 datGetFlag(u32 f) { return sFlag[f]; }
static u32 datGetScenarioMode(void) { return sAnswer; }
static struct { u32 camp; u32 list; } sP4QolEquip;

/* the game's shop list */
typedef struct { int pcId; void *list; int result; } FclShopPartyMember;
typedef struct { void *owner; } FclShopPartyList;
static int sShop[16], sShopCount;
static FclShopPartyMember sRow;
typedef struct { void *obj; } NmNodeT;
typedef struct { int x; } NmContext;
static NmNodeT sNode = { &sRow };
static NmNodeT *nmListAppendNewNode(NmContext *m, int key, int size) { (void)m; (void)size; sShop[sShopCount++] = key; return &sNode; }
static void *fclShopCreateEquipList(s32 mode, u32 pc) { (void)mode; (void)pc; return NULL; }
static int fclPanelStreamCreate(FclShopPartyMember *r) { (void)r; return 0; }

/* the floor */
typedef struct { int pc; } DatUnit;
typedef struct { DatUnit *unit; } Genus;
typedef struct { int made; int ready; } Model;
static struct { s32 charId; Genus *genusBase; Model *mdl; void *resrc; } gFldUnitsPc[4];
typedef struct { int x; } KwlnTask;
static int sType[16], sWeapon[16], sArmor[16], sDestroyed[4], sReattached, sIcons, sFades, sFlushes;
static KwlnTask sIcon;
/* as the game's: the unit and its scene object, which the field releases while the camp is up */
static int K_FldUnit_IsPcActive(s32 slot) { return gFldUnitsPc[slot].genusBase != NULL && gFldUnitsPc[slot].resrc != NULL; }
static u32 datCalcGetHeldWeaponType(DatUnit *u) { return sType[u->pc]; }
static s16 datGetEquipmentIdx(s16 pc, s16 type) { (void)pc; return type; }
static u16 datGetEquipmentId(s16 pc, s16 idx) { return idx == EQUIPMENT_TYPE_WEAPON ? sWeapon[pc] : sArmor[pc]; }
static void K_FldUnit_DestroyPcMdl(s32 slot) { sDestroyed[slot]++; }
static void func_004c43b0(void) { sFlushes++; }
static Model sModels[16];
static Model *K_FldUnit_LoadPcModel(s32 pc) { sModels[pc].made++; sModels[pc].ready = 0; return &sModels[pc]; }
static void mdlDestroyAttachedWpn(Model *m, int k) { (void)m; (void)k; }
static void mdlFileAttachBtlCharWeapons(Model *m) { m->ready = 0; sReattached++; }
static u32 mdlStreamRead(Model *m) { return m->ready; }
static u32 mdlPollAttachedWpnReady(Model *m, int k) { (void)k; return m->ready; }
static KwlnTask *nowLoadingCreateTask(void) { sIcons++; return &sIcon; }
static void nowLoadingRequestFadeOut(KwlnTask *t) { (void)t; sFades++; }
"""

MAIN = r"""
static int fail(const char *what, int trial) { printf("FAIL trial %d: %s\n", trial, what); return 1; }

int main(void)
{
    static const int order[] = { PC_YUKARI, PC_AIGIS, PC_MITSURU, PC_JUNPEI, PC_AKIHIKO, PC_KEN, PC_SHINJIRO_OR_METIS, PC_KOROMARU };
    int t, i, k;

    for (t = 0; t < 40000; t++) {
        s16 members[10];
        int count, want[12], n = 0;
        FclShopPartyList party = { 0 };

        memset(sFlag, 0, sizeof(sFlag));
        for (i = 322; i <= 344; i++) sFlag[i] = rand() & 1;
        sFlag[168] = (rand() % 4) == 0;
        sFlag[82] = rand() & 1;
        sAnswer = rand() & 1;
        sSwitch = 1;
        sShopCount = 0;
        fclShopFillEquipmentMemberList(0, &party);
        want[n++] = PC_HERO;
        for (i = 0; i < 8; i++) {
            const int pc = order[i];
            /* Fuuka's flags are 322..329 in this order (Yukari, Aigis, Mitsuru, Junpei, Akihiko, Ken, Shinjiro/Metis, Koromaru) */
            int in = sFlag[322 + i] != 0;
            for (k = 1; k < sShopCount; k++) in |= sShop[k] == pc;
            if (pc == PC_SHINJIRO_OR_METIS && sFlag[168]) in = 0;
            if (pc == PC_AIGIS && sAnswer) in = 0;
            if (in) want[n++] = pc;
        }
        if (sFlag[340] || sFlag[330]) want[n++] = PC_FUUKA;
        count = p4qolEquipMembers(members, 0);
        if (count != n) return fail("another number of members than the game's lists give", t);
        for (i = 0; i < n; i++) if (members[i] != want[i]) return fail("another member in the list", t);

        sSwitch = 0;
        members[0] = 77;
        if (p4qolEquipMembers(members, 3) != 3 || members[0] != 77) return fail("the list changed with the switch off", t);
    }
    for (i = PC_HERO; i < PC_MAX; i++) {
        sP4QolEquip.list = 0;
        if (!p4qolEquipMayChange(0, i) || p4qolEquipMayChange(1, i)) return fail("switch off: not the game's own rule", i);
        sP4QolEquip.list = 1;
        if (!p4qolEquipMayChange(0, i) || (p4qolEquipMayChange(1, i) != 0) != (i != PC_FUUKA)) return fail("who can be changed", i);
    }

    for (t = 0; t < 20000; t++) {
        DatUnit units[4];
        Genus genus[4];
        Model old[4];
        int changed[4] = { 0 }, any = 0, pc[4] = { 0, PC_YUKARI, PC_JUNPEI, PC_KOROMARU };
        /* the switch as the camp opens and as it closes: it can be turned in the camp's own CONFIG */
        const int atOpen = (rand() % 4) != 0;
        const int atClose = (rand() % 4) != 0;
        const int on = atOpen || atClose;
        const int here = rand() % 4; /* how many friends are with him */

        sSwitch = atOpen;
        memset(sDestroyed, 0, sizeof(sDestroyed));
        sReattached = sIcons = sFades = 0;
        for (i = 1; i < 4; i++) {
            units[i].pc = pc[i];
            genus[i].unit = &units[i];
            old[i].made = 0;
            old[i].ready = 1;
            gFldUnitsPc[i].charId = i <= here ? pc[i] : 0;
            gFldUnitsPc[i].genusBase = i <= here ? &genus[i] : NULL;
            gFldUnitsPc[i].mdl = i <= here ? &old[i] : NULL;
            gFldUnitsPc[i].resrc = NULL; /* released before the camp opened (K_FldUnit_ReleasePcSceneRes(1)) */
            sType[pc[i]] = 1;
            sWeapon[pc[i]] = 100;
            sArmor[pc[i]] = 200;
        }
        p4qolEquipFloorRemember();
        for (i = 1; i < 4; i++) {
            const int what = rand() % 4; /* nothing, another weapon of the type, another type, another armor */
            if (what == 1) sWeapon[pc[i]]++;
            if (what == 2) { sWeapon[pc[i]]++; sType[pc[i]]++; }
            if (what == 3) sArmor[pc[i]]++;
            if (what != 0 && i <= here && on) { changed[i] = what; any = 1; }
        }
        sSwitch = atClose;
        p4qolEquipFloorReload();
        k = 0;
        for (i = 1; i < 4; i++) {
            if (sDestroyed[i] != (changed[i] >= 2)) return fail("a new figure where none was due, or none where one was", t);
            k += changed[i] == 1;
        }
        if (sReattached != k) return fail("the weapons of a changed friend were not put back", t);
        if (sIcons != any) return fail("the loading icon", t);
        if (any && p4qolEquipFloorReady()) return fail("the camp did not wait", t);
        for (i = 1; i < 4; i++) {
            if (changed[i]) gFldUnitsPc[i].mdl->ready = 1;
        }
        if (!p4qolEquipFloorReady() || sFades != any) return fail("the camp never goes on", t);
    }
    printf("OK: 40000 member lists against the game's shop list and Fuuka's flags, 20000 camp visits on a floor\n");
    return 0;
}
"""


def function(text, head):
    """the definition starting at `head` (first line), up to its closing brace in column 0"""
    i = text.index(head)
    j = text.index("\n}\n", i)
    return text[i:j + 3]


def flags(decomp):
    out = []
    for m in re.finditer(r"#define (FLG_(?:MENU_MEMBER|PARTY_CHECK)_\w+|FLG_SHINJIRO_DEAD|FLG_SHOP_MITSURU_AVAILABLE)\s+(\d+)",
                         (decomp / "include" / "g_flags.h").read_text(encoding="utf-8", errors="replace")):
        out.append("#define %s %s" % (m.group(1), m.group(2)))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=str(ROOT / "decomp"))
    ap.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    ap.add_argument("--mutate", choices=["nodead", "active", "atopen"])
    a = ap.parse_args()
    decomp = Path(a.decomp)
    camp = (ROOT / "include" / "p4pc" / "qol_equip_game.inc").read_text(encoding="utf-8").replace("\r\n", "\n")
    floor = (ROOT / "include" / "p4pc" / "qol_equip_floor_game.inc").read_text(encoding="utf-8").replace("\r\n", "\n")
    floor = re.sub(r"^#include.*$|^extern .*$", "", floor, flags=re.M)
    if a.mutate == "atopen":
        floor = floor.replace("        if (p4qolEquipFloorThere(slot)) {", "        if (sP4QolFloorOn && p4qolEquipFloorThere(slot)) {")
    shop = (decomp / "src" / "Event" / "Fcl" / "fclShopMisc.c").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    members = function(camp, "static s32 p4qolEquipMembers(")
    if a.mutate == "nodead":
        members = members.replace("datGetFlag(FLG_SHINJIRO_DEAD) != 0", "0")
    if a.mutate == "active":
        floor = floor.replace("return gFldUnitsPc[slot].genusBase != NULL", "return K_FldUnit_IsPcActive(slot) && gFldUnitsPc[slot].genusBase != NULL")
    code = (PRELUDE + flags(decomp) + function(shop, "s32 fclShopFillEquipmentMemberList(") + members
            + function(camp, "static u32 p4qolEquipMayChange(") + floor + MAIN)
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / "t.c"
        exe = Path(d) / "t.exe"
        c.write_text(code, encoding="utf-8")
        r = subprocess.run([a.cc, "-O2", "-w", str(c), "-o", str(exe)])
        if r.returncode:
            return r.returncode
        out = subprocess.run([str(exe)], timeout=600, capture_output=True, text=True).stdout
        print("\n".join(l for l in out.splitlines() if not l.startswith("p4qol:")))
        return 0 if "OK:" in out else 1


if __name__ == "__main__":
    sys.exit(main())
