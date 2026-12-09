/* A persistent mapped streaming ring for the per-draw uploads (OVERHEAD-PLAN.md section 6 row 5).
 *
 * Why: every skinned draw, near-plane clip and Im2D draw uploaded its vertices with glBufferData(..., GL_STREAM_DRAW / GL_DYNAMIC_DRAW) into a buffer that the previous
 * frame's draw still reads, so the driver orphans it: a new allocation per call, 12-58 KB for a skinned mesh. On Mesa/radeonsi a busy iGPU turned single calls into 0.4-1.7 s
 * (OVERHEAD-PLAN.md 0.3). With GL 4.4 / EXT_buffer_storage the upload is one memcpy into storage that is allocated once and stays mapped; the draw reads it at an
 * offset (the callers point the vertex attributes, or the index offset of glDrawElements, at it) and a fence per frame says when a region may be written again.
 *
 * The API is the same with the render thread on or off: the game thread owns the allocation (a virtual position that only grows), the thread that owns the GL context copies
 * the bytes into the mapping (p4gl_rt.c records the copy with its payload and runs it in order with the draws) and fences the frames. Nothing changes in what the GPU reads: the
 * bytes are the ones glBufferData got. P4PC_STREAM_RING=0 turns it off (the callers then upload as they did); a driver without buffer storage turns it off for the context. */
#ifndef P4PC_RENDER_P4GL_RING_H
#define P4PC_RENDER_P4GL_RING_H

#include <stddef.h>
#include <stdint.h>

#include "p4gl_gl.h"

#define P4GL_RING_NONE ((size_t)-1)

/* Game thread. 1 when the ring exists and works (it is set up on the first call: the extension is looked for, the storage is made and mapped, with the render thread by a round
 * trip). 0: P4PC_STREAM_RING=0, no EXT_buffer_storage / GL 4.4, or the driver refused: every caller keeps its glBufferData path. */
int p4gl_ring_usable(void);
/* The ring's buffer name: bind it as GL_ARRAY_BUFFER / GL_ELEMENT_ARRAY_BUFFER, point the attributes at `offset + member offset`. Valid when p4gl_ring_usable. */
GLuint p4gl_ring_buffer(void);
/* Copies `size` bytes into the ring and returns the byte offset they will be at when a draw issued after this call reads them (16-byte aligned), or P4GL_RING_NONE when this
 * upload does not fit (larger than a fourth of the ring, or the frame has used the whole ring): the caller uploads it with glBufferData instead. Game thread. */
size_t p4gl_ring_put(const void *data, size_t size);
/* Like p4gl_ring_put with the offset aligned to `align` bytes (any size up to 256: 256 for a uniform buffer range, the vertex size for a draw that reads vertex `offset / size`). */
size_t p4gl_ring_put_aligned(const void *data, size_t size, size_t align);
/* The number of presented frames so far: something put in the ring is still there (and unchanged) for the rest of the frame it was put in, not longer. */
unsigned long long p4gl_ring_generation(void);
/* The end of a presented frame on the game thread (the next allocation may not reach back into this frame's bytes). */
void p4gl_ring_note_frame(void);
/* A new GL context replaces the old: forgets the ring (the buffer went with the context) and lets the next use set it up again. */
void p4gl_ring_reset(void);
/* One stderr line with the totals (nothing when the ring never ran). */
void p4gl_ring_report(void);

/* The thread that owns the GL context (the render thread, or the game thread with none) runs these; p4gl_rt.c calls them for the records it replays. */
int p4gl_ring_exec_init(GLuint name, size_t capacity);
void p4gl_ring_exec_put(uint64_t virtualPos, const void *data, size_t size);
void p4gl_ring_exec_frame_end(void);

#endif
