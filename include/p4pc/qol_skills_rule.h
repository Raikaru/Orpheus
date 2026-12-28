/* "Choose skills" (docs/EXTRAS.md): which skills a fusion can offer and how the player's picks take the place of the drawn ones.
 * Plain arrays and no game types, so that tools/p3/tests/qol_skills_test.py can run these against the game's own draw
 * (fclCombineInheritSkills, 0x003D74F0). A persona has 8 skill slots; 0 is an empty slot. */
#ifndef P4PC_QOL_SKILLS_RULE_H
#define P4PC_QOL_SKILLS_RULE_H

#define P4QOL_SKILL_SLOTS 8
#define P4QOL_SKILL_CANDIDATES 64 /* six parents of eight skills are 48 */

/* The result as it was before the game drew: its own skills, without the slots the fusion marks as inherited. */
static inline void p4qolSkillBefore(const unsigned short *skills, const unsigned short *inherited, unsigned short *before)
{
    int i;

    for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
        before[i] = inherited[i] != 0 ? 0 : skills[i];
    }
}

/* How many skills the game drew. */
static inline int p4qolSkillDrawn(const unsigned short *inherited)
{
    int i;
    int n = 0;

    for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
        if (inherited[i] != 0) {
            n++;
        }
    }
    return n;
}

/* Collects one parent's skills: those the result did not have (`before`) and not collected yet, parent by parent, the order the game
 * collects them in. Returns the new count. */
static inline int p4qolSkillCollect(const unsigned short *parent, const unsigned short *before, unsigned short *ids, int n, int cap)
{
    int i, k;

    for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
        const unsigned short skill = parent[i];
        int known = skill == 0;

        for (k = 0; k < P4QOL_SKILL_SLOTS && !known; k++) {
            known = before[k] == skill;
        }
        for (k = 0; k < n && !known; k++) {
            known = ids[k] == skill;
        }
        if (!known && n < cap) {
            ids[n++] = skill;
        }
    }
    return n;
}

/* Every skill the draw could have given: of the collected ones, those the game's weight for the result is not 0. Returns how many. */
static inline int p4qolSkillKeep(unsigned short *ids, const int *weights, int n)
{
    int i;
    int kept = 0;

    for (i = 0; i < n; i++) {
        if (weights[i] != 0) {
            ids[kept++] = ids[i];
        }
    }
    return kept;
}

/* Puts the player's picks where the drawn skills were: the result of before the draw, each pick in the first empty slot (as the
 * game's datPersonaSetSkill does), the new slots marked as inherited. */
static inline void p4qolSkillApply(unsigned short *skills, unsigned short *inherited, const unsigned short *picks, int npicks)
{
    unsigned short before[P4QOL_SKILL_SLOTS];
    int i, p;

    p4qolSkillBefore(skills, inherited, before);
    for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
        skills[i] = before[i];
        inherited[i] = 0;
    }
    for (p = 0; p < npicks && p < P4QOL_SKILL_SLOTS; p++) {
        for (i = 0; i < P4QOL_SKILL_SLOTS; i++) {
            if (skills[i] == 0) {
                skills[i] = picks[p];
                inherited[i] = picks[p];
                break;
            }
        }
    }
}

#endif
