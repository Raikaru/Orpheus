#ifndef P4PC_MOD_SAVE_TRANSPORT_H
#define P4PC_MOD_SAVE_TRANSPORT_H
/* Persona 3: there is no mod host, so the memory-card device has nothing to route into a mod sidecar. This is the do-nothing form of
 * Izanagi's transport: every query answers "not routed", so the card code
 * takes its direct, retail path. A mod layer for Orpheus would implement these. */
#include "save_transaction.h"
#include <stddef.h>
#include <stdint.h>

typedef int (*P4SaveConfirmFn)(const char *warning);
typedef void (*P4SaveErrorFn)(const char *operation, const char *reason);

static inline void p4_mod_save_transport_error(const char *operation, const char *reason) { (void)operation; (void)reason; }
static inline int p4_mod_save_transport_requires_stage(const char *card, const char *slot) { (void)card; (void)slot; return 0; }
static inline int p4_mod_save_transport_begin(const char *card, unsigned slot, const void *image, size_t size, char *error, size_t cap)
{ (void)card; (void)slot; (void)image; (void)size; (void)error; (void)cap; return 0; }
static inline void p4_mod_save_transport_abort(void) {}
static inline int p4_mod_save_transport_saving(void) { return 0; }
static inline int p4_mod_save_transport_in_flight(void) { return 0; }
static inline int p4_mod_save_transport_route(const char *card, const char *slot, const char *file, char *out, size_t capacity)
{ (void)card; (void)slot; (void)file; (void)out; (void)capacity; return 0; }
static inline int p4_mod_save_transport_written(const char *card, const char *slot, const char *file, uint32_t offset, uint32_t size,
                                                char *error, size_t cap)
{ (void)card; (void)slot; (void)file; (void)offset; (void)size; (void)error; (void)cap; return 0; }
static inline int p4_mod_save_transport_loaded(const P4SaveTransaction *t, const void *image, size_t size, char *error, size_t cap)
{ (void)t; (void)image; (void)size; (void)error; (void)cap; return 0; }
static inline void p4_mod_save_transport_load_abort(void) {}
#endif
