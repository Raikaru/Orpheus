/* What the thread that owns the GL context does when the window's surface goes away and comes back (Android: a phone call, the home button, the screen
 * going off; src/render/p4gl_rt.c, tests/surface_rebind_test.c).
 *
 * The surface is not made again at the moment the app is resumed: the app's resume event and the system's new surface arrive on different threads in either
 * order. A context bound at the resume event, before the new surface existed, was bound to nothing (a surfaceless make-current succeeds on most drivers), every
 * later swap failed quietly, and the game ran on under a black picture. So the binding is not an event but a state: a bind is wanted from the first failed swap
 * or the resume event until a make-current has left a surface bound, whatever order those things came in. */
#ifndef P4PC_RENDER_P4GL_SURFACE_H
#define P4PC_RENDER_P4GL_SURFACE_H

typedef struct {
    int wanted;            /* a bind is wanted: the swap failed, or the app resumed, and no bind has found a surface since */
    unsigned failedSwaps;  /* swaps that failed since the last bind that found a surface */
    unsigned waits;        /* binds that found no surface yet since the last one that did */
    unsigned rebinds;      /* binds that found a surface after being wanted */
} P4GlSurfaceHealth;

enum { P4GL_SURFACE_BOUND = 0, P4GL_SURFACE_WAIT = 1, P4GL_SURFACE_CONTEXT_FAILED = 2 };

/* The swap's result (non-zero = it presented). A failed swap wants a bind. */
static inline void p4gl_surface_swapped(P4GlSurfaceHealth *h, int presented)
{
    if (presented) {
        h->failedSwaps = 0;
    } else {
        h->failedSwaps++;
        h->wanted = 1;
    }
}

/* The app came back (SDL_EVENT_DID_ENTER_FOREGROUND): whatever the context was bound to is the old surface or none. */
static inline void p4gl_surface_resumed(P4GlSurfaceHealth *h)
{
    h->wanted = 1;
}

/* Should the thread try a make-current before its next swap? */
static inline int p4gl_surface_wanted(const P4GlSurfaceHealth *h)
{
    return h->wanted;
}

/* The result of a make-current: `made` is its return value, `surface` whether a drawable is bound afterwards (eglGetCurrentSurface(EGL_DRAW) is not
 * EGL_NO_SURFACE). A make-current that failed is the context lost; one that bound nothing keeps the bind wanted and is tried again at the next swap. */
static inline int p4gl_surface_bound(P4GlSurfaceHealth *h, int made, int surface)
{
    if (!made) {
        return P4GL_SURFACE_CONTEXT_FAILED;
    }
    if (!surface) {
        h->waits++;
        return P4GL_SURFACE_WAIT;
    }
    if (h->wanted) {
        h->rebinds++;
    }
    h->wanted = 0;
    h->waits = 0;
    h->failedSwaps = 0;
    return P4GL_SURFACE_BOUND;
}

#endif
