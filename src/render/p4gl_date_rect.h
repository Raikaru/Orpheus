/* The pixels a model draw with the destination alpha test can reach, so that its snapshot of the frame buffer copies only those.
 *
 * A draw that tests the destination alpha (the GS's DATE) reads the frame buffer as it was before the draw: the port copies the target to a texture and the fragment shader
 * fetches the texel at its own window position (p4gl_atomic.c, `texelFetch(uDest, ivec2(gl_FragCoord.xy))`). It never fetches a texel outside the pixels of its own triangles, so
 * the copy needs only the rectangle those triangles cover. A battle frame has 60 to 80 such draws (the characters' outline and shadow passes); copying the whole target for each
 * moved 4.6 MB each at the phone's default 2x (1280x896) and was the larger part of the frame's GPU time on an Adreno 650 (a battle at 2x: 11.5 ms of which 7 ms the copies).
 *
 * The rectangle is the screen bounds of the eight corners of the mesh's object-space bounds: the projection is a projective map, so with every corner in front of the camera the
 * mesh lies inside the convex hull of the projected corners. A bound that reaches the camera plane (w at or below the epsilon) or is not finite has no such hull: no rectangle,
 * the caller copies everything, as it always did. Two pixels of margin cover the rasteriser's rounding. The result is the exact same picture as the full copy: the same texels are read. */
#ifndef P4GL_DATE_RECT_H
#define P4GL_DATE_RECT_H

/* No libm call: the model draw path is a game object (the CRT guard), and floorf/ceilf/isfinite may be library calls. */

#define P4GL_DATE_RECT_MARGIN 2
#define P4GL_DATE_RECT_MIN_W 1e-4f

/* mvp: the packed column-major matrix of the vertex shader (clip = M * (x, y, z, 1): clip_i = m[i] x + m[4 + i] y + m[8 + i] z + m[12 + i]); bmin/bmax: the bounds of the positions
 * the matrix is applied to; (vx, vy, vw, vh): the GL viewport; (tw, th): the target's size. Returns 1 and the half-open rectangle rect = {x0, y0, x1, y1} in target pixels, clamped to
 * the target (x1 <= x0 or y1 <= y0: no pixel can be reached), or 0 when the whole target must be copied. */
static inline int p4gl_date_finite(float v)
{
    return v == v && v < 1e30f && v > -1e30f;
}

/* floor and ceiling of a float already clamped to +-1e6 */
static inline int p4gl_date_floor(float v)
{
    const int i = (int)v;
    return (float)i > v ? i - 1 : i;
}

static inline int p4gl_date_ceil(float v)
{
    const int i = (int)v;
    return (float)i < v ? i + 1 : i;
}

static inline int p4gl_date_rect(const float mvp[16], const float bmin[3], const float bmax[3], int vx, int vy, int vw, int vh, int tw, int th, int rect[4])
{
    float lox = 1e30f, loy = 1e30f, hix = -1e30f, hiy = -1e30f;
    int corner;

    if (vw <= 0 || vh <= 0 || tw <= 0 || th <= 0) return 0;
    for (corner = 0; corner < 8; corner++) {
        const float x = (corner & 1) != 0 ? bmax[0] : bmin[0];
        const float y = (corner & 2) != 0 ? bmax[1] : bmin[1];
        const float z = (corner & 4) != 0 ? bmax[2] : bmin[2];
        const float cx = mvp[0] * x + mvp[4] * y + mvp[8] * z + mvp[12];
        const float cy = mvp[1] * x + mvp[5] * y + mvp[9] * z + mvp[13];
        const float cw = mvp[3] * x + mvp[7] * y + mvp[11] * z + mvp[15];
        float sx, sy;

        if (!(cw > P4GL_DATE_RECT_MIN_W) || !p4gl_date_finite(cx) || !p4gl_date_finite(cy) || !p4gl_date_finite(cw)) return 0;
        sx = (float)vx + (cx / cw * 0.5f + 0.5f) * (float)vw;
        sy = (float)vy + (cy / cw * 0.5f + 0.5f) * (float)vh;
        if (!p4gl_date_finite(sx) || !p4gl_date_finite(sy)) return 0;
        lox = sx < lox ? sx : lox;
        hix = sx > hix ? sx : hix;
        loy = sy < loy ? sy : loy;
        hiy = sy > hiy ? sy : hiy;
    }
    /* Clamp before the integer conversion: a mesh near the camera plane projects far outside the target. */
    lox = lox < -1e6f ? -1e6f : lox > 1e6f ? 1e6f : lox; loy = loy < -1e6f ? -1e6f : loy > 1e6f ? 1e6f : loy;
    hix = hix < -1e6f ? -1e6f : hix > 1e6f ? 1e6f : hix; hiy = hiy < -1e6f ? -1e6f : hiy > 1e6f ? 1e6f : hiy;
    rect[0] = p4gl_date_floor(lox) - P4GL_DATE_RECT_MARGIN;
    rect[1] = p4gl_date_floor(loy) - P4GL_DATE_RECT_MARGIN;
    rect[2] = p4gl_date_ceil(hix) + 1 + P4GL_DATE_RECT_MARGIN;
    rect[3] = p4gl_date_ceil(hiy) + 1 + P4GL_DATE_RECT_MARGIN;
    if (rect[0] < 0) rect[0] = 0;
    if (rect[1] < 0) rect[1] = 0;
    if (rect[2] > tw) rect[2] = tw;
    if (rect[3] > th) rect[3] = th;
    return 1;
}

#endif
