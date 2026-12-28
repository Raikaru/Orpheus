#!/usr/bin/env python3
"""Host test of "Choose skills" (include/p4pc/qol_skills_rule.h) against the game's own draw.

The draw is taken from the decomp as it is (the text of fclCombineSkillWeight, the inherit step table and fclCombineInheritSkills
of src/Event/Fcl/fclCombineMisc.c, with its two skill rank maps and weight table) and compiled with small stand-ins for the list,
the persona calls and RpRandom. Over random parents, results and skill tables it checks that:

  1. every skill the game draws is one the picker offers, and the number drawn is the number the player gets to pick;
  2. every skill the picker offers is one the game can draw (many seeds: nothing offered that only the picker could give);
  3. the picks take the drawn skills' place: the result's own skills stay, the picks are added and marked, nothing else changes.

    python tools/p3/tests/qol_skills_test.py [--decomp DIR] [--cc gcc]
    python tools/p3/tests/qol_skills_test.py --mutate noweight    must FAIL (the picker offering skills of weight zero)
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

PRELUDE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32;
#define FCL_INHERIT_FALLBACK_COLUMN 18
#define FCL_INHERIT_WEIGHT_SCALE 10
typedef struct { u16 id; u16 skills[8]; } DatPersonaWork;
typedef struct { s8 attr; } DatSkillAttr;
typedef struct { u8 skillInheritanceWeightRow; } DatPersonaTableEntry;
static DatSkillAttr gDatSkillAttrTable[624];
static DatPersonaTableEntry gPersonaTable[256];
typedef struct NmNode { struct NmNode *next; u32 key; } NmNode;
typedef struct NmList { NmNode *head; s32 count; } NmList;
typedef struct NmContext { NmList list; } NmContext;
static NmContext *nmListAllocContext(int a, void *b, void *c, void *d) { (void)a; (void)b; (void)c; (void)d; return calloc(1, sizeof(NmContext)); }
static NmNode *nmListAppendNewNode(NmContext *x, int a, int b) {
    NmNode *n = calloc(1, sizeof(NmNode)), **p = &x->list.head; (void)a; (void)b;
    while (*p) p = &(*p)->next;
    *p = n; x->list.count++; return n;
}
static NmNode *nmListFindNodeByKey(NmContext *x, NmList *l, u32 key) { NmNode *n; (void)x; for (n = l->head; n; n = n->next) if (n->key == key) return n; return NULL; }
static void nmListRemoveAndFreeNode(NmContext *x, NmList *l, NmNode *node) {
    NmNode **p = &l->head; (void)x;
    while (*p && *p != node) p = &(*p)->next;
    if (*p) { *p = node->next; l->count--; free(node); }
}
static void nmListDestroyContext(NmContext *x) { while (x->list.head) nmListRemoveAndFreeNode(x, &x->list, x->list.head); free(x); }
#define RwMalloc(n, hint) malloc(n)
#define RwFree(p) free(p)
#define K_Assert(file, line) do { printf("K_Assert %s:%d\n", file, (int)(line)); exit(3); } while (0)
static int datPersonaFindSkillIdx(DatPersonaWork *p, u16 s) { int i; for (i = 0; i < 8; i++) if (p->skills[i] == s) return i; return -1; }
static void datPersonaSetSkill(DatPersonaWork *p, u16 s) { int i; for (i = 0; i < 8; i++) if (p->skills[i] == 0) { p->skills[i] = s; return; } }
static s32 datPersonaCountValidSkills(DatPersonaWork *p) { int i, n = 0; for (i = 0; i < 8; i++) n += p->skills[i] != 0; return n; }
static u32 sSeed;
static u32 RpRandom(void) { sSeed = sSeed * 1103515245u + 12345u; return (sSeed >> 8) & 0x7fffffffu; }
static int sMode;
static int datGetScenarioMode(void) { return sMode; }
"""

MAIN = r"""
#include "p4pc/qol_skills_rule.h"
/* the picker's list, built the way include/p4pc/qol_skills_game.inc builds it; `all` set: no skill is left out for its weight */
static int offer(const unsigned short *const *parents, int np, const unsigned short *before, DatPersonaWork *result,
                 unsigned short *ids, int all)
{
    int weights[64], i, n = 0;
    for (i = 0; i < np; i++) n = p4qolSkillCollect(parents[i], before, ids, n, 64);
    for (i = 0; i < n; i++) weights[i] = all ? 1 : fclCombineSkillWeight(result, ids[i]);
    return p4qolSkillKeep(ids, weights, n);
}
static u32 sRoll = 20260101u;
static int roll(int n) { sRoll = sRoll * 1664525u + 1013904223u; return (int)((sRoll >> 16) % (u32)n); }
#define CHECK(c, ...) do { if (!(c)) { printf("FAIL trial %d: ", trial); printf(__VA_ARGS__); printf("\n"); return 1; } } while (0)

int main(void)
{
    int trial, i, j, k, choices = 0, exhaustive = 0, offeredAll = 0, drawnAll = 0;
    for (trial = 0; trial < 20000; trial++) {
        DatPersonaWork parents[6], before, result;
        DatPersonaWork *inputs[6];
        const unsigned short *lists[6];
        unsigned short out[64], skills[8], marks[8], beforeSkills[8], picks[8];
        int np = 2 + roll(5), pool = 20 + roll(300), ncand, drawn, expect, total = 0, open;
        sMode = roll(2);
        for (i = 0; i < 624; i++) gDatSkillAttrTable[i].attr = (s8)(roll(20) - 1);
        for (i = 0; i < 256; i++) gPersonaTable[i].skillInheritanceWeightRow = (u8)roll(18);
        memset(&before, 0, sizeof before);
        before.id = (u16)(1 + roll(200));
        for (i = roll(8); i > 0; i--) { u16 s = (u16)(1 + roll(pool)); if (datPersonaFindSkillIdx(&before, s) == -1) datPersonaSetSkill(&before, s); }
        for (i = 0; i < np; i++) {
            memset(&parents[i], 0, sizeof parents[i]);
            for (j = roll(9); j > 0; j--) { u16 s = (u16)(1 + roll(pool)); if (datPersonaFindSkillIdx(&parents[i], s) == -1) datPersonaSetSkill(&parents[i], s); }
            inputs[i] = &parents[i];
            lists[i] = parents[i].skills;
            total += datPersonaCountValidSkills(&parents[i]);
        }
        result = before;
        sSeed = (u32)trial * 2654435761u;
        fclCombineInheritSkills(&result, inputs, np);
        for (i = 0; i < 8; i++) marks[i] = result.skills[i] != before.skills[i] ? result.skills[i] : 0;   /* fclCombineBuildResult */
        drawn = p4qolSkillDrawn(marks);
        p4qolSkillBefore(result.skills, marks, beforeSkills);
        CHECK(memcmp(beforeSkills, before.skills, sizeof beforeSkills) == 0, "the result before the draw is not recovered");
        ncand = offer(lists, np, beforeSkills, &result, out, MUTATE);
        for (i = 0; i < 8; i++) {
            if (!marks[i]) continue;
            for (k = 0; k < ncand && out[k] != marks[i]; k++) {}
            CHECK(k < ncand, "the game drew skill %d, the picker does not offer it", marks[i]);
        }
        open = 8 - datPersonaCountValidSkills(&before);
        {   /* what the game itself can collect, whatever the picker under test offers */
            unsigned short real[64];
            int nreal = offer(lists, np, beforeSkills, &result, real, 0);
            expect = nreal == 0 || open == 0 || total == 0 ? 0 : fclCombineInheritCount(total);
            if (expect > open) expect = open;
            if (expect > nreal) expect = nreal;
        }
        CHECK(drawn == expect, "drawn %d, expected %d (candidates %d, open %d, parents' skills %d)", drawn, expect, ncand, open, total);
        drawnAll += drawn;
        offeredAll += ncand;
        if (drawn == 0 || ncand <= drawn) continue;   /* no picker */
        choices++;
        for (i = 0; i < drawn; i++) {   /* any `drawn` different candidates */
            int again = 1;
            while (again) {
                picks[i] = out[roll(ncand)];
                for (again = 0, k = 0; k < i; k++) again |= picks[k] == picks[i];
            }
        }
        memcpy(skills, result.skills, sizeof skills);
        p4qolSkillApply(skills, marks, picks, drawn);
        CHECK(p4qolSkillDrawn(marks) == drawn, "after the choice %d marks, not %d", p4qolSkillDrawn(marks), drawn);
        for (i = 0, k = 0; i < 8; i++) {
            if (marks[i]) { CHECK(skills[i] == marks[i] && before.skills[i] == 0 && marks[i] == picks[k], "slot %d marked wrong", i); k++; }
            else CHECK(skills[i] == before.skills[i], "slot %d changed: %d -> %d", i, before.skills[i], skills[i]);
        }
        if (trial % 40 == 0 && ncand <= 24) {   /* everything offered can be drawn */
            char seen[64] = {0};
            int left = ncand, seed;
            for (seed = 1; seed < 200000 && left > 0; seed++) {
                DatPersonaWork again = before;
                sSeed = (u32)seed * 2246822519u;
                fclCombineInheritSkills(&again, inputs, np);
                for (i = 0; i < 8; i++)
                    if (again.skills[i] != before.skills[i])
                        for (k = 0; k < ncand; k++)
                            if (out[k] == again.skills[i] && !seen[k]) { seen[k] = 1; left--; }
                if (seed > 2000 * ncand && left > 0) break;
            }
            CHECK(left == 0, "%d of %d offered skills were never drawn by the game", left, ncand);
            exhaustive++;
        }
    }
    printf("OK: %d fusions (%d with a choice), %d skills drawn by the game, all offered; %d offer lists drawn out completely (%d skills offered in all)\n",
           trial, choices, drawnAll, exhaustive, offeredAll);
    return 0;
}
"""


def cut(text, start, end):
    a = text.index(start)
    b = text.index(end, a)
    return text[a:b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=str(ROOT / "decomp"))
    ap.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    ap.add_argument("--mutate", choices=["noweight"])
    a = ap.parse_args()
    src = (Path(a.decomp) / "src/Event/Fcl/fclCombineMisc.c").read_text(encoding="utf-8", errors="replace")
    maps = "".join(cut(src, "static char sFclSkillRankMap%s[624]" % n, "};") + "};\n" for n in ("Journey", "Answer"))
    draw = cut(src, "typedef struct FclCombineInheritStep", "/* Entry of the skill inheritance")
    code = PRELUDE + maps + draw + "\n#define MUTATE %d\n" % (a.mutate == "noweight") + MAIN
    with tempfile.TemporaryDirectory() as tmp:
        c = Path(tmp) / "qol_skills_test.c"
        exe = Path(tmp) / "qol_skills_test.exe"
        c.write_text(code, encoding="utf-8")
        r = subprocess.run([a.cc, "-O2", "-w", "-I", str(ROOT / "include"), str(c), "-o", str(exe)])
        if r.returncode:
            return r.returncode
        return subprocess.run([str(exe)], timeout=600).returncode


if __name__ == "__main__":
    sys.exit(main())
