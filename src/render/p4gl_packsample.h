/* Where a 2D (Im2D) rectangle reads its texture above 1x.
 *
 * The game's own pictures are read once per PS2 pixel: every screen pixel of that cell shows the PS2's sample. A texture pack image holds several texels
 * per PS2 pixel, so read that way it is cut down to the 640x448 grid by picking single texels (blocks, black speckles and broken lines on the HD
 * portraits). It is read at every screen pixel instead, as PCSX2 reads it at a higher internal resolution, but never outside the span between the PS2's
 * own first and last sample of the rectangle: a picture cut out of a bigger sheet (the glyphs, the window pieces) takes nothing from its neighbour, and
 * the edge is half an original texel inside a 1:1 cut-out whatever offset the game gives its coordinates. Frame and camera copies are read at every
 * screen pixel without that limit, as before.
 *
 * Only the full-size picture is read, as PCSX2 does for a draw the game does not mipmap: in a smaller mip level the texels along a piece's edge are already
 * mixed with what lies beside it in the sheet (the middle of the message box is one texel column stretched over 579 pixels: it came out see-through). Where a
 * screen pixel covers more than the two texels a bilinear read takes, several reads inside the piece are averaged instead (p4gl_pack_taps).
 *
 * No GL calls here, so tools/p3/tests/pack_sample_test.c can walk the rule. */
#ifndef P4GL_PACKSAMPLE_H
#define P4GL_PACKSAMPLE_H

/* uCellContinuousUV */
#define P4GL_UV_PS2_PIXEL 0    /* one sample per PS2 pixel */
#define P4GL_UV_SCREEN_PIXEL 1 /* frame and camera copies */
#define P4GL_UV_PACK_IMAGE 2   /* texture pack images: per screen pixel, inside the PS2's samples */

static inline int p4gl_uv_sampling(int frameOrCamera, int packImage)
{
    return frameOrCamera ? P4GL_UV_SCREEN_PIXEL : packImage ? P4GL_UV_PACK_IMAGE : P4GL_UV_PS2_PIXEL;
}

/* Reads of a pack image along one screen axis, for a pixel that covers `texels` of its texels: a bilinear read takes two of them. */
#define P4GL_PACK_TAPS_MAX 4
static inline int p4gl_pack_taps(double texels)
{
    int n = 1;

    while (n < P4GL_PACK_TAPS_MAX && texels > 2.0 * n + 0.02) n++;
    return n;
}

/* GLSL for both rect-cell shaders: the position (RenderWare's 2D coordinates) of the PS2's sample of a cell. It needs the uniforms uCanvas, uCellNative
 * and uViewport. The limit in P4GL_UV_PACK_IMAGE is clamp(position, p4CellSample(first cell), p4CellSample(last cell)). */
#define P4GL_CELL_SAMPLE_GLSL                                                                                                  \
    "vec2 p4CellSample(vec2 cell) {\n"                                                                                         \
    "    bool identity=uCanvas==vec4(1.0,1.0,0.0,0.0);\n"                                                                      \
    "    if(identity && uCellNative==uViewport) return cell;\n"                                                                \
    "    vec2 p=(cell+vec2(0.5))*uViewport/uCellNative;\n"                                                                     \
    "    if(!identity) p=(p-uViewport*0.5-uCanvas.zw*vec2(1.0,-1.0)*uViewport*0.5)/uCanvas.xy+uViewport*0.5;\n"                \
    "    return p-vec2(0.5);\n"                                                                                                \
    "}\n"

/* A pack image at the screen pixel `physical` (from the top left corner). It needs the above, the rectangle (vRect, vCells, vUVQ0..3, cellWeights), uTexture
 * and uBorder. The colours are averaged by their alpha, as the picture of all the reads blended one by one would be: an empty texel's colour does not count. */
#define P4GL_PACK_SAMPLE_GLSL                                                                                                  \
    "float p4PackTaps(float texels) { return clamp(ceil((texels-0.02)*0.5),1.0,4.0); }\n"                                      \
    "vec4 p4PackSample(vec2 physical) {\n"                                                                                     \
    "    vec2 p=physical*uViewport/uCellPhysical, pixel=uViewport/uCellPhysical;\n"                                            \
    "    if(uCanvas!=vec4(1.0,1.0,0.0,0.0)) {\n"                                                                               \
    "        p=(p-uViewport*0.5-uCanvas.zw*vec2(1.0,-1.0)*uViewport*0.5)/uCanvas.xy+uViewport*0.5;\n"                          \
    "        pixel/=uCanvas.xy;\n"                                                                                             \
    "    }\n"                                                                                                                  \
    "    p-=vec2(0.5);\n"                                                                                                      \
    "    vec2 lo=p4CellSample(vCells.xy), hi=p4CellSample(vCells.zw-vec2(1.0)), size=vec2(textureSize(uTexture,0));\n"         \
    "    vec2 uv=vUVQ0.xy/vUVQ0.z, perPixel=pixel/(vRect.zw-vRect.xy);\n"                                                      \
    "    vec2 du=abs(vUVQ1.xy/vUVQ1.z-uv)*size*perPixel.x, dv=abs(vUVQ2.xy/vUVQ2.z-uv)*size*perPixel.y;\n"                     \
    "    vec2 n=vec2(p4PackTaps(max(du.x,du.y)),p4PackTaps(max(dv.x,dv.y)));\n"                                                \
    "    vec4 sum=vec4(0.0);\n"                                                                                                \
    "    vec3 plain=vec3(0.0);\n"                                                                                              \
    "    for(float y=0.5;y<n.y;y+=1.0) for(float x=0.5;x<n.x;x+=1.0) {\n"                                                      \
    "        vec4 w=cellWeights(clamp(p+pixel*(vec2(x,y)/n-vec2(0.5)),lo,hi));\n"                                              \
    "        vec3 uvq=vUVQ0*w.x+vUVQ1*w.y+vUVQ2*w.z+vUVQ3*w.w;\n"                                                              \
    "        uv=uvq.xy/uvq.z+vec2(1.0)/(size*64.0);\n"                                                                         \
    "        vec4 t=uBorder!=0 ? p4SampleBorder(uTexture,uv,uBorder) : textureLod(uTexture,uv,0.0);\n"                         \
    "        if(n.x*n.y==1.0) return t;\n"                                                                                     \
    "        sum+=vec4(t.rgb*t.a,t.a);\n"                                                                                      \
    "        plain+=t.rgb;\n"                                                                                                  \
    "    }\n"                                                                                                                  \
    "    float a=sum.a/(n.x*n.y);\n"                                                                                           \
    "    return sum.a>0.0 ? vec4(sum.rgb/sum.a,a) : vec4(plain/(n.x*n.y),a);\n"                                                \
    "}\n"

#endif
