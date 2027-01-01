/* Which texels a 2D rectangle reads above 1x (src/render/p4gl_packsample.h), walked along one axis as the rect-cell shaders walk it.
 *
 * A texture pack image must be read at the screen pixel (its detail reaches the screen) and never outside the span between the PS2's first and last sample of
 * the rectangle (a picture cut out of a sheet takes nothing from its neighbour), from the full-size image only. The game's own pictures keep one sample per PS2
 * pixel. */
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "p4gl_packsample.h"

static int sFail;

/* p4CellSample() of the header, identity canvas */
static double cellSample(int cell, double view, double native)
{
    return view == native ? cell : (cell + 0.5) * view / native - 0.5;
}

/* the position one screen pixel reads for a rectangle of cells [c0, c1) */
static double position(int pixel, int scale, int c0, int c1, int mode)
{
    double p;

    if (mode == P4GL_UV_PS2_PIXEL) return cellSample(pixel / scale, 640, 640);
    p = (pixel + 0.5) / scale - 0.5;
    if (mode == P4GL_UV_PACK_IMAGE) p = fmin(fmax(p, cellSample(c0, 640, 640)), cellSample(c1 - 1, 640, 640));
    return p;
}

/* A cut-out of `texels` original texels at `u0` of a sheet, drawn over `cells` PS2 pixels; `half` is the game's half-texel offset on its coordinates;
 * the pack image holds `pack` texels per original texel. */
static void rect(const char *name, int scale, int u0, int texels, int cells, double half, int pack, int packImage)
{
    const int c0 = 10, c1 = c0 + cells, mode = p4gl_uv_sampling(0, packImage);
    const double step = (double)texels / cells;
    const double first = u0 + half, last = u0 + half + (cells - 1) * step; /* the PS2's own first and last sample */
    static char read[4096];
    int distinct = 0, outside = 0, notPs2 = 0, inSpan = 0;

    memset(read, 0, sizeof read);
    for (int pixel = c0 * scale; pixel < c1 * scale; pixel++) {
        const double u = u0 + half + (position(pixel, scale, c0, c1, mode) - c0) * step;
        const double ps2 = u0 + half + (cellSample(pixel / scale, 640, 640) - c0) * step;
        const int texel = (int)floor(u * pack + 1e-7);

        if (u < first - 1e-9 || u > last + 1e-9) outside++;
        if (fabs(u - ps2) > 1e-9) notPs2++;
        if (texel >= 0 && texel < 4096 && !read[texel]) read[texel] = 1, distinct++;
    }
    for (int texel = (int)ceil(first * pack); texel <= (int)floor(last * pack); texel++) inSpan++;
    if (!packImage) {
        if (notPs2) sFail = 1, printf("FAIL %s x%d: the game's own picture left the PS2's samples at %d pixels\n", name, scale, notPs2);
        return;
    }
    /* as many of the pack image's texels as the pixels can show */
    {
        const double perPixel = step * pack / scale; /* pack texels between two screen pixels */
        const int want = (int)((perPixel <= 1.0 ? inSpan : inSpan / perPixel) * 0.9);

        if (distinct < want) sFail = 1, printf("FAIL %s x%d: %d texels of the pack image read, %d can be shown\n", name, scale, distinct, want);
    }
    if (outside) sFail = 1, printf("FAIL %s x%d: %d pixels read outside the PS2's own span\n", name, scale, outside);
}

/* A bilinear read of the full-size image at texel position x. */
static double bilinear(const double *image, int count, double x)
{
    const double at = x - 0.5;
    const int i = (int)floor(at);
    const double f = at - i, a = i >= 0 && i < count ? image[i] : 0.0, b = i + 1 >= 0 && i + 1 < count ? image[i + 1] : 0.0;

    return a * (1.0 - f) + b * f;
}

/* What one screen pixel of a rectangle shows of a pack image along one axis, as p4PackSample reads it: the PS2's samples run from u0 in `step` original texels. */
static double shown(const double *image, int count, int pack, double u0, double step, int cells, int pixel, double scale)
{
    const int n = p4gl_pack_taps(step * pack / scale);
    double sum = 0.0;

    for (int i = 0; i < n; i++) {
        double p = (pixel + 0.5 + (i + 0.5) / n - 0.5) / scale - 0.5;

        p = fmin(fmax(p, 0.0), cells - 1.0);
        sum += bilinear(image, count, (u0 + p * step) * pack + 1.0 / 64.0);
    }
    return sum / n;
}

/* The message box (GitHub issue 19): its middle is the last column of a piece that ends a quarter of an original texel further on, beside empty space, stretched
 * over 579 PS2 pixels; the height is drawn 1:1. A smaller mip level has that column half empty. */
static void window_middle(void)
{
    enum { PACK = 4, COUNT = 256 * PACK };
    static double sheet[COUNT];

    for (int i = 204 * PACK; i < 212 * PACK + 1; i++) sheet[i] = 1.0;
    for (double scale = 1.0; scale <= 5.0; scale += 0.25) {
        for (int pixel = 0; pixel < (int)(579 * scale); pixel++) {
            const double got = shown(sheet, COUNT, PACK, 212.0, 0.0, 579, pixel, scale);

            if (fabs(got - 1.0) > 1e-9) {
                sFail = 1, printf("FAIL message box x%.2f: pixel %d shows %.3f of the box's middle\n", scale, pixel, got);
                return;
            }
        }
    }
}

/* Fine lines (two texels light, two dark) of a pack image much bigger than the screen: no pixel may pick one line out. */
static void fine_lines(int pack, double scale)
{
    enum { ORIGINAL = 64, MAX = 16 };
    static double image[ORIGINAL * MAX];
    double lo = 1.0, hi = 0.0;

    for (int i = 0; i < ORIGINAL * pack; i++) image[i] = (i & 2) ? 1.0 : 0.0;
    for (int pixel = (int)(4 * scale); pixel < (int)((ORIGINAL - 4) * scale); pixel++) {
        const double got = shown(image, ORIGINAL * pack, pack, 0.5, 1.0, ORIGINAL, pixel, scale);

        lo = fmin(lo, got);
        hi = fmax(hi, got);
    }
    if (lo < 0.2 || hi > 0.8) sFail = 1, printf("FAIL %dx picture at x%.2f: fine lines come out from %.2f to %.2f\n", pack, scale, lo, hi);
}

int main(void)
{
    window_middle();
    fine_lines(8, 1080.0 / 448.0);
    fine_lines(8, 720.0 / 448.0);
    fine_lines(8, 1.0);
    fine_lines(16, 1080.0 / 448.0);
    if (strstr(P4GL_PACK_SAMPLE_GLSL, "textureLod(uTexture,uv,0.0)") == NULL) sFail = 1, printf("FAIL the shader no longer reads the full-size image\n");
    if (p4gl_uv_sampling(1, 0) != P4GL_UV_SCREEN_PIXEL || p4gl_uv_sampling(1, 1) != P4GL_UV_SCREEN_PIXEL)
        sFail = 1, printf("FAIL a frame copy is no longer read at the screen pixel\n");
    for (int scale = 2; scale <= 8; scale++) {
        for (int packImage = 0; packImage <= 1; packImage++) {
            rect("1:1 cut-out, half-texel coordinates", scale, 40, 32, 32, 0.5, 4, packImage);
            rect("1:1 cut-out, whole coordinates", scale, 40, 32, 32, 0.0, 4, packImage);
            rect("window edge stretched", scale, 40, 4, 40, 0.5, 4, packImage);
            rect("picture drawn smaller", scale, 0, 512, 448, 0.0, 4, packImage);
        }
    }
    printf("%s\n", sFail ? "pack_sample_test: FAILED" : "pack_sample_test: all checks passed");
    return sFail;
}
