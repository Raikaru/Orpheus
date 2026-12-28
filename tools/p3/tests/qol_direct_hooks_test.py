#!/usr/bin/env python3
"""qol_direct_hooks_test.py SRC OUT [CC]: who pays for an item in a fight: the piece of btlTargetUpdateCommandCostPacket (0x002D8110) as config/mirror_fixes.txt leaves it, compiled with
stand-ins for the game's calls and src/platform/qol_direct.c. An item told to a friend at his wheel leaves the hero's bag and never touches his 12 slots (an item in none of them would be
counted down behind the last one); everything else is what the replaced lines do. No disc. Exit 0 = all checks pass."""
import os
import re
import subprocess
import sys

src, out = sys.argv[1], sys.argv[2]
cc = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("CC", "cc")
os.makedirs(out, exist_ok=True)
rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(src, "config/mirror_fixes.txt"), encoding="utf-8", errors="surrogateescape")]
rows = [f for f in rows if len(f) >= 4 and f[0] == "src/Battle/btlEfficacy.c" and f[3].startswith("[extras direct_commands]")]
assert len(rows) == 1, rows

# The build takes the function after a "// FUN_..." line for the one the game's tables point to. A row whose text starts with that function must not put another function in front of it: the
# game's pointer would lead to the new one (a boss's command view was lost that way, the hero's too).
DEF = re.compile(r"^(?:[A-Za-z_][\w ]*[ *]+)(\w+)\([^;{}]*\)\s*\{", re.M)
for line in open(os.path.join(src, "config/mirror_fixes.txt"), encoding="utf-8", errors="surrogateescape"):
    f = line.rstrip("\n").split("\t")
    if len(f) >= 4 and f[3].startswith("[extras direct_commands]"):
        was, now = (DEF.search(t.replace("\\n", "\n")) for t in f[1:3])
        assert not was or was.start() or was.group(1) == now.group(1), "%s: %s stands before %s, which the game's tables point to" % (f[0], now.group(1), was.group(1))
old, new = (rows[0][i].replace("\\n", "\n") for i in (1, 2))

REST = r'''
                                  (u16)(value - 1));
            }
            else
            {
                u16 i; u16 value;
                for (i = 0; i < 0xc; i++) { value = sSlots[i].id; if (state == value) break; }
                sSlots[i].n--;
            }
        }
'''
CODE = r'''
#include <stdint.h>
#include <stdio.h>
#include "p4pc/qol.h"
#include "p4pc/qol_direct.h"
typedef uint16_t u16; typedef int16_t s16;
static int sOn, sBag[128];
static struct { u16 id; s16 n; } sSlots[13];
int p4qol_on(int id) { return id == P4QOL_DIRECT_COMMANDS && sOn; }
int p4qol_value(const char *n, int f) { (void)n; return f; }
int p4qol_set_value(const char *n, int v) { (void)n; (void)v; return 0; }
uint32_t datGetScenarioMode(void) { return 0; }
uint32_t datGetFlag(int32_t b) { (void)b; return 0; }
int32_t datGetAuxData(int32_t i) { (void)i; return 0; }
void datSetAuxData(int32_t i, int32_t v) { (void)i; (void)v; }
static u16 datGetItemCount(s16 pc, s16 item) { return pc == 1 ? (u16)sBag[item - 4000] : 0; }
static void datSetItemCount(s16 pc, s16 item, u16 n) { if (pc == 1) sBag[item - 4000] = n; }
typedef struct { int id; } DatUnit; typedef struct { DatUnit *datUnit; } BtlUnit; typedef struct { struct { u16 itemId; } target; } BtlAction;
static void before(BtlUnit *unit, BtlAction *action) { {
''' + old + REST + r''' }
static void after(BtlUnit *unit, BtlAction *action) { {
''' + new + REST + r''' }
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)
static void reset(void) { for (int i = 0; i < 13; i++) sSlots[i].id = 0, sSlots[i].n = 0; sSlots[2].id = 4001; sSlots[2].n = 2; sBag[1] = 5; sBag[27] = 1; }
int main(void)
{
    DatUnit hero = {1}, yukari = {2}; BtlUnit h = {&hero}, y = {&yukari}; BtlAction medicine = {{4001}}, gem = {{4027}};
    void (*cost[2])(BtlUnit *, BtlAction *) = {before, after};

    for (int i = 0; i < 2; i++) { /* the hero, and a friend on the game's tactics: no difference */
        reset(); cost[i](&h, &medicine); CHECK(sBag[1] == 4 && sSlots[2].n == 2);
        reset(); cost[i](&y, &medicine); CHECK(sBag[1] == 5 && sSlots[2].n == 1);
    }
    reset(); before(&y, &gem); CHECK(sBag[27] == 1 && sSlots[12].n == -1); /* the fault this row keeps out */
    sOn = 1;
    reset(); p4direct_wheel_open(2); p4direct_item_chosen(4001); after(&y, &medicine); CHECK(sBag[1] == 4 && sSlots[2].n == 2);
    reset(); p4direct_wheel_open(2); p4direct_item_chosen(4027); after(&y, &gem); CHECK(sBag[27] == 0 && sSlots[12].n == 0 && sSlots[2].n == 2);
    reset(); p4direct_turn_begins(); after(&y, &medicine); CHECK(sBag[1] == 5 && sSlots[2].n == 1);
    puts("PASS who pays for the item");
    return 0;
}
'''
c, exe = os.path.join(out, "qol_direct_cost.c"), os.path.join(out, "qol_direct_cost")
open(c, "w", encoding="utf-8").write(CODE)
subprocess.run([cc, "-std=gnu11", "-w", "-I" + os.path.join(src, "include"), "-o", exe, c, os.path.join(src, "src/platform/qol_direct.c"), "-lm"], check=True)
sys.exit(subprocess.run([exe]).returncode)
