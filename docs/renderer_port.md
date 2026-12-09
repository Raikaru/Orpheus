# Renderer

Izanagi replaces the PS2 sky2 device and pipeline seams with a native renderer.
The game and RenderWare still own scene traversal, materials and draw ordering;
port code translates their requests into graphics operations. The implementation
is in `src/render/`, with RenderWare-facing overrides in `src/platform/` and
`overrides/`.

## RenderWare and GS behavior

The device supplies RenderWare's system requests, render-state operations and
standard functions. Pipeline nodes handle the platform-specific work that would
otherwise produce PS2 DMA, GIF and VIF packets. Port changes should preserve the
game's guest data layouts and the ordering of its draws, not translate hardware
packets instruction by instruction.

Materials animate through RpMatFX: the game's UV animation interpolators rewrite a
material's UV transform matrix every frame (eye and mouth sheets, scrolling TV and
portal surfaces, battle arena backdrops). The atomic and world-sector draws read
that matrix from the material's matfx record and apply it to the vertex UVs before
sampling, as the GS pipeline did. `render_smoke` checks the frame sequences of a
stepped (blink) and a scrolling (portal, arena) transform on both draw paths.

The dual-texture effect of RpMatFX (effect kinds 4 and 6) draws a material's triangles a second time with another texture over the first, with the
material's own RwBlendFunction pair, no alpha test and no depth write. The second pass reads the geometry's (or world sector's) second UV set
(`texCoords[1]`); the atomic vertex carries both sets. The Dojima living room's walls use it for the shared 128x128 wall-shadow texture: without
the pass every wall is a few levels too bright, and drawing it with the first UV set instead of the second over-darkens them.

Effects that rewrite a geometry's vertices every frame (RpGeometryLock, new vertices, RpGeometryUnlock: the strike's star and rays, 62 atomics) are drawn from the atomic cache, whose key includes the geometry's `lockedSinceLastInst` word. RenderWare clears that word when it instances a geometry; the port's cache entry is the instance, so the word is cleared when the entry takes the vertices and the next lock changes the key. Left set, the first frame's vertices were drawn for ever and the star was never seen. `render_smoke` locks, moves and relocks a geometry and checks the pixels and the cleared word.

The environment-map effect (kind 2) draws the triangles a second time with the environment texture looked up by the camera-space normal, added to the frame
(ALPHA 0x68, FIX 0x80), tinted by the effect's coefficient, fogged to black, with no alpha test and the game's depth write. Its colour is faint (the umbrellas'
coefficient is 0.1); what matters is the depth: a material whose first pass fails its alpha test under AFAIL FB_ONLY or RGB_ONLY writes no depth there, and the
environment pass, which has no alpha test, writes it over every pixel of the triangles. The vinyl umbrella canopies of the rainy mornings (alpha 0x39 under GEQUAL 0x5f,
RGB_ONLY) are drawn that way, and without the pass the walls drawn after them painted over the canopies. `render_smoke` draws such an atomic and a farther quad after it.

A draw with a vertex closer than the camera's near plane is drawn from a copy of its triangles clipped at that plane (`draw_crosses_camera_plane`, `clip_near_prepare` in
`src/render/p4gl_atomic.c`), as the retail pipe clips them before the GS sees them: the new vertices take the colour, UVs and fog of the 3D points. The GS interpolates the Gouraud colour and the
fog byte affinely in screen space, which the atomic shader emulates by scaling both with the clip w and dividing by the interpolated w; that is exact while every vertex is in front of the
camera, but a vertex behind it has a negative w and the scaled values blow up (Izanagi's public issue 19, "the line": a rain-mist slab from in front of the camera to behind it drew a bright band
with a hard edge). The draw's bounds (the cache entry's, found at the build) clear most draws without touching their vertices; the entry keeps the vertices of the first draw that crossed the plane
(`cpuVerts`, Izanagi `a338b1d0c4`, the vertex reuse cache; `P4PC_NEAR_CACHE=0`, an Orpheus-only switch, fills them again on every draw; pixel- and audio-identical to the cache, 2-3% of the CPU of the lounge, camp menu and fight) for the next
ones; skinned meshes are left alone; `P4PC_NEARPLANE=0` turns the clipping off for comparisons. Im3D and PTank draws (vertices transformed to clip space on the CPU,
`p4gl_im3d.c` `near_cut`) are cut the same way: triangle lists, strips and fans with a vertex outside the near plane become cut triangle lists. Only the near plane is clipped: the screen sides are
not (the GS rasterises the unclipped triangle and the shader's interpolation is exact there). Imported from Izanagi `3a63ed4ccb`, `a338b1d0c4`, `53aae31ad0`, with 001307 (`947b030dc8`: `fill_vertices` writes the bounds' start values out; Apple clang made the loop a `memset_pattern16` call the CRT guard
rejects, which no compiler of this tree does) (docs/platform/performance.md "Izanagi's performance work in Orpheus" has the pictures that changed in Persona 3, "an earlier batch" the cache switch and the 001307 check).

The Im2D draws with ALPHA_1 0x48 / 0x42 (and 0x68 / 0x62 with a FIX other than 0 and 128) are blended **as the GS does**: `Cd + ((Cs * A) >> 7)` and `Cd - ((Cs * A + 127) >> 7)`, the arithmetic shift flooring, where the GL blend
(`GL_SRC_ALPHA, GL_ONE`) rounds and so reads about half a level too bright on every glow, fade and HUD gradient. The fragment shader writes `min(255, (Cs * A) >> 7)` (`P4GL_GSBLEND_ZF_STMT`, `p4gl_gsblend.h`; the
destination-alpha-test programs carry it themselves) and the blend is the fixed-function `GL_ONE, GL_ONE` (`GL_FUNC_REVERSE_SUBTRACT` for SUB): no frame buffer read, no copy. Exact on round-to-nearest targets (Izanagi's check over
all 16.7M `(Cs, A, Cd)` triples), ADD exact and SUB not on a truncating one (llvmpipe). Imported from Izanagi `871eafa7bd` / `27613fb0cb` (001309), **on by default**, `P4PC_GS_BLEND_IM2D_ZF=0` restores the GL blend. Only that slice of
Izanagi's exact blend: the Ad / FIX / OVER blends through a copy or the framebuffer fetch and the halo fuser belong to the TV world's `8cc0b3dc57` and are not here. Why default on, in Persona 3: against retail frames of PCSX2's
software GS (the lounge, three dates) the pixels it changes are 1.3 levels too bright with the GL blend and 0.0-0.4 with it, and 94% of their smooth part (43% before) is within one level of retail; 34 of 49 captures of the New
Game route move, by at most 4 levels (docs/platform/performance.md "an earlier batch").

GS behavior that matters to output includes alpha and destination-alpha tests,
colour and depth write masks, blending, indexed texture and palette handling,
and the pixel-centre convention. Texture sampling and raster coverage must remain
consistent when rendering at enhanced resolution. See
[video and presentation](platform/video_presentation.md) for the player-facing
resolution, aspect and presentation settings.

Cameras have a projection type. Most are perspective; the field's shadow camera is parallel (`RwCameraSetProjectionType(camera, 2)`):
its x and y are camera-space coordinates over the view window with no divide by depth, and depth is linear between its near and far planes.
`p4gl_camera_object_matrix` builds the matrix for both, so a draw into the 128x128 shadow texture stays the size the game placed it.
A perspective matrix there shrinks the player to one texel and the ground shadow disappears.

## 10. OpenGL ES 3.0 path (one renderer source for Windows, Linux, macOS, Android and iOS)

The default renderer uses the OpenGL ES 3.0 subset. Set `P4PC_GL_API=gl` to
request desktop OpenGL 3.3 core where available; `P4PC_GL_API=gles` selects the
ES path. macOS uses ANGLE for its ES path, with desktop OpenGL as a fallback
when an ES display is unavailable. See [macOS](platform/macos.md) for package
and platform limitations.

## Resolution and widescreen

The game's main virtual coordinates remain 640×448. Resolution controls change
physical render-target size, not guest coordinates. Widescreen changes the
camera's horizontal view while retaining the interface layout; presentation
then fits the render target to the drawable. Native-size captures compare
directly, and scaled captures require an appropriate reduction before comparing
against a native-size reference. See [video and presentation](platform/video_presentation.md).

## Testing and diagnostics

The renderer smoke tests exercise real renderer paths and require a graphics
context. Tests that load game files require a disc image and executable supplied
by the user; image-comparison tests also need their reference captures. Those
files and resulting captures do not belong in the repository. See
[testing](platform/testing.md) and [BUILDING.md](../BUILDING.md) for the public
build and test workflow. A successful build or synthetic fixture alone does not
establish visual or gameplay equivalence on every GPU.
