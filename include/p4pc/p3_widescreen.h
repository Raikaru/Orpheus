/* The 16:9 layout of Persona 3 FES (docs/p3/WIDESCREEN.md). video.aspect = 16:9 (or auto, or a hand-written N:M, when nearer 16:9 than 4:3) makes the game lay out for a 16:9 frame
 * itself, as the community PCSX2 widescreen patch for SLUS-21621 does (its authors: nemesis2000, devina, CeruleansBlue, Arapapa, The Calculator, Alexankitty;
 * THIRD_PARTY.md): the 3D view window is 16:9 and the interface keeps its 640x448 coordinates, stretched over the wide frame, with the patch's x
 * constants and scales. The changes are source-level rows of config/widescreen_sites.tsv (tools/p3/p3_widescreen.py), every one guarded by p3ws_active(). */
#ifndef P4PC_P3_WIDESCREEN_H
#define P4PC_P3_WIDESCREEN_H

#ifdef __cplusplus
extern "C" {
#endif

/* 1 when the game lays out for 16:9 (decided once, at the first call after the settings are read; auto needs p3ws_decide_auto). */
int p3ws_active(void);
/* auto: the window (drawable) size decides, once: 16:9 or 4:3, whichever leaves less of it in bars (16:9 from about 1.54:1 up). */
void p3ws_decide_auto(int width, int height);
/* p3ws_active() for the title screen's rows: off when a file mod replaces the title art (video.widescreen_title, docs/MODS.md). */
int p3ws_title_active(void);
/* The event camera's field of view for the wide picture: fov / 1.2578125 (the patch's zoom fix), unless video.cutscene_fov = wide. */
float p3ws_scene_fov(float fov);

#ifdef __cplusplus
}
#endif
#endif
