/* Hooks the Persona 4 RenderWare library (cmake/p3/065-p4rw.cmake) calls that belong to Izanagi's parked layers (Golden mode, the lockstep alignment
 * harness): inactive here, as in a retail-faithful Izanagi run. */
#include <stdint.h>

int p4pc_align_rng_calls_enabled;                          /* lockstep alignment harness off */
void p4pc_align_rng_call(uint32_t draw, const void *caller) { (void)draw; (void)caller; }
int p4_golden_ai_native_seed(uint32_t seed) { (void)seed; return 0; }       /* Golden mode off: the retail generator runs */
int p4_golden_ai_native_random(uint32_t *value) { (void)value; return 0; }
