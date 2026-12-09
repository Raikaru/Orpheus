/* P3_NO_COUNTERPART (include/p4pc/p3_addr.h): a Persona 4 retail address that has no Persona 3 counterpart is a logged failure, never a silent
 * access to Persona 3 memory. */
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#include "p4pc/guest.h"
#include "p4pc/input_script.h"
#include "p4pc/p3_addr.h"
#include "p4pc/tables.h"

/* A table indexed by a Persona 4 address (`base + i * 4`) stays inside the block for any plausible index; the block is zero, never retail memory. */
#define P3_SCRATCH_BYTES (1u << 20)
static uint8_t p3_scratch[P3_SCRATCH_BYTES] __attribute__((aligned(4096)));

#define P3_SITES 512
static struct {
    const char *site;
    uint32_t p4_addr;
} p3_sites[P3_SITES];
static unsigned p3_site_count;

uint32_t p3_no_counterpart(uint32_t p4_addr, const char *site)
{
    unsigned i;

    for (i = 0; i < p3_site_count; i++) {
        if (p3_sites[i].site == site || strcmp(p3_sites[i].site, site) == 0) {
            if (p3_sites[i].p4_addr == p4_addr) {
                return P4_H2G(p3_scratch);
            }
        }
    }
    if (p3_site_count < P3_SITES) {
        p3_sites[p3_site_count].site = site;
        p3_sites[p3_site_count].p4_addr = p4_addr;
        p3_site_count++;
    }
    /* Logged once per site (and address): the trap name carries both. The stored name must outlive the call: the site string is a literal. */
    p4pc_trap_args(site, p4_addr, __builtin_return_address(0), NULL);
    return P4_H2G(p3_scratch);
}

/* Diagnostics and capture tooling only observe the game: log the site once and carry on with the zero block. */
uint32_t p3_no_counterpart_soft(uint32_t p4_addr, const char *site)
{
    unsigned i;

    for (i = 0; i < p3_site_count; i++) {
        if (p3_sites[i].p4_addr == p4_addr && (p3_sites[i].site == site || strcmp(p3_sites[i].site, site) == 0)) {
            return P4_H2G(p3_scratch);
        }
    }
    if (p3_site_count < P3_SITES) {
        p3_sites[p3_site_count].site = site;
        p3_sites[p3_site_count].p4_addr = p4_addr;
        p3_site_count++;
    }
    fprintf(stderr, "p3: Persona 4 address 0x%08x at %s has no Persona 3 counterpart (diagnostic reads zeros)\n", (unsigned)p4_addr, site);
    return P4_H2G(p3_scratch);
}

void p3_note_no_counterpart(const char *what)
{
    static const char *noted[64];
    static unsigned count;
    unsigned i;

    for (i = 0; i < count; i++) {
        if (noted[i] == what || strcmp(noted[i], what) == 0) {
            return;
        }
    }
    if (count < sizeof noted / sizeof noted[0]) {
        noted[count++] = what;
    }
    fprintf(stderr, "p3: %s: Persona 4 addresses with no Persona 3 counterpart are inert\n", what);
}

/* P4PC_HERO_LOG=1: the position of every player-character collision controller (resource ids below 100) once per flip, `[hero flip=N id=I] x y z` on stderr.
 * P4PC_HERO_TELEPORT=flip,x,y,z[;flip,x,y,z...] (up to 8): at the first update on or after each flip the protagonist (id 0) is put at (x,y,z) and the two party
 * members behind him (90 units apart): a debugging aid for reaching a Tartarus shadow, or the way back, without a long walk, so a fight can be examined (the game's own
 * collision and encounter code do the rest). Called from K_FldFrame_UpdateCtlTask through a late mirror row (config/mirror_fixes_late.txt); never part of a result. */
extern uint32_t p4pc_flip_count(void);

#define HERO_TELE_MAX 8

/* P4PC_SCENE_LOG=1: when the scene manager changes (a field scene was loaded), the field's own tables on stderr: `[scene flip=N mgr=M]`, the hit-box table records of the field
 * (`FldHitRecord`: required flags with their current values, script index, destination major/minor/entry: an area transition or an event), the hit boxes (type 13/21:
 * corners in x/z, y), the NPC / model / marker lists (types 3, 10, 14-19), and the player units. The doors, events and exits of every scene a scripted run passes through
 * (what `<audio-work>/gdb/pos2.gdb` read with a debugger): a debugging aid, never part of a result. Called from the same hook as the hero log. */
extern void *K_Field_Get(void);
extern uint32_t datGetFlag(int32_t bit);

static uint32_t sc_rd32(uint32_t a)
{
    uint32_t v;

    memcpy(&v, P4_G2H(a), 4);
    return v;
}

static void sc_rdf3(uint32_t a, float *f)
{
    memcpy(f, P4_G2H(a), 12);
}

/* the name of procedure `idx` of the field's script (ScrHeader "FLW0": entry table at +0x20, 16 bytes each {type, ?, count, offset}; type 0 is the procedure table of 32-byte records
 * whose first 24 bytes are the name: the string the engine prints as `procedure start <name>`) */
static const char *sc_prcd_name(uint32_t buf, unsigned idx, char *out)
{
    uint32_t n, k;

    out[0] = 0;
    if (buf == 0 || idx == 0xffffu) {
        return out;
    }
    n = sc_rd32(buf + 0x10u);
    for (k = 0; k < n && k < 8; k++) {
        uint32_t e = buf + 0x20u + 16u * k;

        if (sc_rd32(e) == 0 && idx < sc_rd32(e + 8)) {
            memcpy(out, P4_G2H(buf + sc_rd32(e + 12) + 32u * idx), 24);
            out[24] = 0;
            break;
        }
    }
    return out;
}

static void p4pc_scene_dump(uint32_t flip)
{
    static uint32_t last_mgr, last_field;
    uint32_t sc = sc_rd32(0x007cd540u), mgr, field, t, h, fld, cnt, td;
    unsigned n, i;
    float c[3], e[3], v[4][3], p[3];
    void *fp;

    if (sc == 0) {
        return;
    }
    mgr = sc_rd32(sc + 8);
    field = (sc_rd32(sc) << 16) | (sc_rd32(sc + 4) & 0xffffu);   /* MtScene fldMajorId, fldMinorId: the area name f<major>_<minor> */
    if (mgr == 0 || (mgr == last_mgr && field == last_field)) {
        return;
    }
    last_mgr = mgr;
    last_field = field;
    fprintf(stderr, "[scene flip=%u mgr=%x field=f%03u_%03u]\n", flip, mgr, field >> 16, field & 0xffffu);
    fp = K_Field_Get();
    if (fp != NULL) {
        fld = P4_H2G(fp);
        cnt = sc_rd32(fld + 0x1144u);
        td = sc_rd32(fld + 0x1148u);
        for (i = 0; i < cnt && i < 64 && td != 0; i++) {
            uint8_t rec[0x2c];
            int32_t fl3[3];
            char fs[96] = "", pname[32];
            unsigned k;

            memcpy(rec, P4_G2H(td + 0x2cu * i), 0x2c);
            memcpy(fl3, rec, 12);
            for (k = 0; k < 3; k++) {
                if (fl3[k] != -1) {
                    char one[24];

                    snprintf(one, sizeof one, " %d=%u", fl3[k], (unsigned)datGetFlag(fl3[k]));
                    strncat(fs, one, sizeof fs - strlen(fs) - 1);
                }
            }
            fprintf(stderr, "[scene TBL %u] flags=[%s ] mode=%u prompt=%u bgm=%u script=%u(%s) dest=%u/%u/%u npc=%u/%u snd=%d area=%u\n", i, fs, rec[12], rec[13],
                    *(uint16_t *)(rec + 14), *(uint16_t *)(rec + 16), sc_prcd_name(sc_rd32(fld + 0x1048u), *(uint16_t *)(rec + 16), pname), *(uint16_t *)(rec + 18), *(uint16_t *)(rec + 20), *(uint16_t *)(rec + 22), *(uint16_t *)(rec + 24),
                    *(uint16_t *)(rec + 26), *(int32_t *)(rec + 28), *(uint32_t *)(rec + 32));
        }
    }
    for (t = 1; t < 22; t++) {
        h = sc_rd32(mgr + 4 * t);
        for (n = 0; h != 0 && n < 300; n++) {
            if (t != 13 && t != 21 && !(t >= 14 && t <= 19) && t != 3 && t != 10) {
                uint16_t oid;

                memcpy(&oid, P4_G2H(h), 2);
                sc_rdf3(h + 4, p);
                fprintf(stderr, "[scene RESX t=%u id=%04x] at (%.0f,%.0f,%.0f)\n", t, oid, p[0], p[1], p[2]);
            }
            uint16_t tid;

            memcpy(&tid, P4_G2H(h), 2);
            sc_rdf3(h + 4, p);
            if (t == 13 || t == 21) {
                sc_rdf3(h + 0x104, c);
                sc_rdf3(h + 0x110, e);
                for (i = 0; i < 4; i++) {
                    sc_rdf3(h + 0x11c + 12 * i, v[i]);
                }
                fprintf(stderr, "[scene HIT t=%u id=%04x] center=(%.0f,%.0f,%.0f) x=%.0f..%.0f z=%.0f..%.0f\n", t, tid, c[0], c[1], c[2],
                        v[0][0] < v[3][0] ? v[0][0] : v[3][0], v[0][0] < v[3][0] ? v[3][0] : v[0][0], v[0][2] < v[3][2] ? v[0][2] : v[3][2], v[0][2] < v[3][2] ? v[3][2] : v[0][2]);
            } else if (t >= 14 && t <= 19) {
                sc_rdf3(h + 0x100, c);
                fprintf(stderr, "[scene RES t=%u id=%04x] at (%.0f,%.0f,%.0f)\n", t, tid, c[0], c[1], c[2]);
            } else if (t == 3 || t == 10) {
                fprintf(stderr, "[scene RES t=%u id=%04x] at (%.0f,%.0f,%.0f)\n", t, tid, p[0], p[1], p[2]);
            }
            h = sc_rd32(h + 0xf8);
        }
    }
}

void p4pc_hero_log(unsigned int res_type_id, float *pos)
{
    static int on = -1;
    static int scene_on = -1;
    static int ntele;
    static unsigned tele_flip[HERO_TELE_MAX];
    static float tele_pos[HERO_TELE_MAX][3];
    static unsigned tele_done[HERO_TELE_MAX];
    unsigned id = res_type_id & 0x3ffu;
    int k;

    if (on < 0) {
        const char *e = getenv("P4PC_HERO_LOG");
        const char *t = getenv("P4PC_HERO_TELEPORT");

        on = e != NULL && e[0] == '1';
        while (t != NULL && *t != '\0' && ntele < HERO_TELE_MAX) {
            int used = 0;

            if (sscanf(t, "%u,%f,%f,%f%n", &tele_flip[ntele], &tele_pos[ntele][0], &tele_pos[ntele][1], &tele_pos[ntele][2], &used) < 4) {
                break;
            }
            ntele++;
            t += used;
            if (*t == ';') {
                t++;
            }
        }
    }
    if (scene_on < 0) {
        const char *s = getenv("P4PC_SCENE_LOG");

        scene_on = s != NULL && s[0] == '1';
    }
    if (scene_on) {
        p4pc_scene_dump(p4pc_flip_count());
    }
    if (id >= 100) {
        return;
    }
    p4pc_input_script_hero(id, pos);   /* P4PC_INPUT_SCRIPT: the hero's position, and its `teleport` step */
    for (k = 0; k < ntele; k++) {
        if (id < 3 && !(tele_done[k] & (1u << id)) && p4pc_flip_count() >= tele_flip[k]) {
            tele_done[k] |= 1u << id;   /* the first update of each member on or after the flip (a member that stands still runs no update on the flip itself) */
            pos[0] = tele_pos[k][0] - 90.0f * (float)id;
            pos[1] = tele_pos[k][1];
            pos[2] = tele_pos[k][2] + 70.0f * (float)id;
        }
    }
    if (on) {
        fprintf(stderr, "[hero flip=%u id=%u] %d %d %d\n", (unsigned)p4pc_flip_count(), id, (int)pos[0], (int)pos[1], (int)pos[2]);
    }
}
