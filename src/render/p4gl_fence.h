/* Bounded GPU frames in flight, and a finished GPU when the process ends.
 *
 * Why (Windows, found 12/8): WGL and Vulkan put no limit on how much work a process queues for the GPU. A run that is not paced by a vsync swap (a hidden window,
 * P4PC_OFFSCREEN, P4PC_TURBO, no vsync) can queue thousands of submissions; dxgkrnl.sys keeps one non-paged pool entry (tag DxPd, ~8 KB) per submission that has not
 * retired, and when the process then dies with its GL context alive (TerminateProcess, taskkill /F, exit(1), a crash) those entries are never freed until the next reboot.
 * 1.8 million of them (about 14 GB) had piled up on the maintainer's PC. A glFinish and a context destroy before the process ends free everything, and a ring of two fences
 * keeps the queue at two frames while it runs, so even a forced kill leaves almost nothing (docs/p3/LOCAL-RUN.md "The Windows GPU kernel leak", docs/p3/bug-classes.md).
 *
 * The entry points are resolved once per context (p4gl_fence_bind) and called on whichever thread owns the context: the render thread (p4gl_rt.c, once a frame) or the
 * game thread (p4gl_context.c) when there is none. */
#ifndef P4PC_RENDER_P4GL_FENCE_H
#define P4PC_RENDER_P4GL_FENCE_H

/* The context is current on this thread: resolves glFinish and the sync-object calls. Forgets every fence of an earlier context (they are not waited for or deleted). */
void p4gl_fence_bind(void);
/* Frames the GPU may hold at once: 0 = not bounded (the swap or P4PC_GLFINISH already paces the queue), 1..4. Takes effect at the next frame end. */
void p4gl_fence_set_depth(int frames);
int p4gl_fence_depth(void);
/* Once a frame, after its last GL call and swap: marks the frame with a fence and, when `depth` frames are already queued, waits for the oldest. */
void p4gl_fence_frame_end(void);
/* glFinish on the calling thread's context: everything queued has run. Safe to call with no context (nothing happens); the pointer was resolved by p4gl_fence_bind, so
 * this calls no SDL function (the crash handler uses it). */
void p4gl_fence_finish(void);
/* Drops the fences without waiting (the context is gone or about to be replaced). */
void p4gl_fence_reset(void);
/* One stderr line with the totals (frames fenced, time waited, how often the GPU had not yet passed the fence of `depth` frames back, the longest wait), nothing when the
 * ring never ran. The stall count is this process's own measure of its GPU queue: poolcount.py's Via5/DxPd are SYSTEM-wide (every GPU process of the PC, other users' runs
 * included: hundreds of thousands during another lane's burst), so only a count of 0 here proves that the process itself never queued more than `depth` frames. */
void p4gl_fence_report(void);

#endif
